# Nur bestehendes IAP-Produkt und versionsgebundene Lokalisierungen; keine Preise, Bilder oder Einreichung.
module GaleriQIAPTexts
  PRODUCT_ID = "com.mrdevn4ever.photomaid.pro"
  DISPLAY_NAME = "GaleriQ Pro"
  TYPE = "NON_CONSUMABLE"
  EDITABLE_STATE = "PREPARE_FOR_SUBMISSION"
  CLOSED_STATES = %w[ACCEPTED APPROVED REPLACED_WITH_NEW_VERSION REJECTED DEVELOPER_REJECTED].freeze

  def self.expected(metadata)
    source = File.read(File.join(metadata, "iap-pro.md"), encoding: "UTF-8")
    header = "Produkt-ID `#{PRODUCT_ID}` · Typ: Nicht-verbrauchbar · Referenzname: #{DISPLAY_NAME}"
    raise "IAP-Quelle: Produkt-ID/Referenzname weichen ab" unless source.include?(header)

    values = {}
    source.each_line do |line|
      next unless line.start_with?("|")
      next if line.start_with?("| Sprache |", "|---|")
      match = /\A\| ([a-z]{2,3}(?:-[A-Za-z0-9]+)?) \| ([^|\r\n]+) \| ([^|\r\n]+) \|\r?\n?\z/.match(line)
      raise "IAP-Quelle: ungültige Tabellenzeile" unless match
      locale, name, description = match.captures
      raise "IAP-Quelle: doppeltes Locale #{locale}" if values.key?(locale)
      raise "IAP-Quelle: Name/Beschreibung für #{locale} ungültig" if name != DISPLAY_NAME || description.empty? || description.length > 55
      values[locale] = { "name" => name, "description" => description }
    end
    store_locales = Dir.children(metadata).select { |locale| File.directory?(File.join(metadata, locale)) }.sort
    raise "IAP-Quelle: nicht exakt 50 Store-Locales" unless values.keys.sort == store_locales && values.length == 50
    values
  end

  # API-Listen vollständig paginieren: 50 erwartete Zeilen sind kein Beweis ohne links.next.
  def self.list(client, path)
    response = client.get("#{path}?limit=200")
    items = []
    visited = []
    loop do
      data = response.body.fetch("data")
      raise "IAP-API: ungültige Liste #{path}" unless data.is_a?(Array)
      items.concat(data)
      next_url = response.next_url
      break if next_url.nil?
      raise "IAP-API: zyklische Pagination #{path}" if visited.include?(next_url)
      visited << next_url
      response = response.next_page
    end
    items
  end

  def self.localizations(client, version_id)
    list(client, "/v1/inAppPurchaseVersions/#{version_id}/localizations")
  end

  def self.verified_count(rows, expected)
    by_locale = rows.group_by { |row| row.fetch("attributes").fetch("locale") }
    good = expected.count do |locale, value|
      by_locale[locale]&.length == 1 &&
        by_locale[locale].first.fetch("attributes").values_at("name", "description") == value.values_at("name", "description")
    end
    [good, by_locale.keys.sort == expected.keys.sort && by_locale.values.all? { |v| v.length == 1 }]
  end

  def self.readback!(client, version_id, expected)
    rows = localizations(client, version_id) # frischer API-GET nach allen Schreibzugriffen
    good, exact_set = verified_count(rows, expected)
    raise "IAP-Readback FAIL: #{good}/50 exakt, Locale-Menge #{exact_set ? 'gleich' : 'abweichend'}" unless good == 50 && exact_set
    "IAP-Readback PASS: #{good}/50 Locales; Anzeigename und Beschreibung exakt identisch"
  end

  def self.sync(client:, app:, metadata:)
    expected = expected(metadata)
    products_path = "/v1/apps/#{app.id}/inAppPurchasesV2"
    products = list(client, products_path)
    matches = products.select { |p| p.fetch("attributes").fetch("productId") == PRODUCT_ID }
    raise "IAP: Produkt-ID mehrfach vorhanden" if matches.length > 1

    raise "IAP: bestehendes GaleriQ-Pro-Produkt nicht gefunden; kein neues Produkt anlegen" if matches.empty?
    product_created = 0
    product = matches.first
    raise "IAP: falscher Produkttyp" unless product.fetch("attributes").fetch("inAppPurchaseType") == TYPE
    product_id = product.fetch("id")
    versions_path = "/v2/inAppPurchases/#{product_id}/versions"
    versions = list(client, versions_path)
    drafts = versions.select { |v| v.fetch("attributes").fetch("state") == EDITABLE_STATE }
    raise "IAP: mehrere bearbeitbare Versionen" if drafts.length > 1

    version_created = 0
    if drafts.empty?
      latest = versions.max_by { |v| v.fetch("attributes").fetch("version").to_i }
      if latest
        state = latest.fetch("attributes").fetch("state")
        raise "IAP: Version #{state} ist nicht bearbeitbar" unless CLOSED_STATES.include?(state)
      end
      client.post("/v1/inAppPurchaseVersions", {
        data: { type: "inAppPurchaseVersions",
                relationships: { inAppPurchase: { data: { type: "inAppPurchases", id: product_id } } } }
      })
      version_created = 1
      versions = list(client, versions_path)
      drafts = versions.select { |v| v.fetch("attributes").fetch("state") == EDITABLE_STATE }
      raise "IAP: neue bearbeitbare Version nicht eindeutig ausgelesen" unless drafts.length == 1
    end
    version_id = drafts.first.fetch("id")
    rows = localizations(client, version_id)
    by_locale = rows.group_by { |row| row.fetch("attributes").fetch("locale") }
    raise "IAP: zusätzliche oder doppelte Locales in bearbeitbarer Version" if
      (by_locale.keys - expected.keys).any? || by_locale.values.any? { |v| v.length != 1 }

    created = 0
    updated = 0
    expected.each do |locale, value|
      current = by_locale[locale]&.first
      if current.nil?
        client.post("/v2/inAppPurchaseLocalizations", {
          data: { type: "inAppPurchaseLocalizations", attributes: value.merge("locale" => locale),
                  relationships: { version: { data: { type: "inAppPurchaseVersions", id: version_id } } } }
        })
        created += 1
      elsif current.fetch("attributes").values_at("name", "description") != value.values_at("name", "description")
        client.patch("/v2/inAppPurchaseLocalizations/#{current.fetch('id')}", {
          data: { type: "inAppPurchaseLocalizations", id: current.fetch("id"), attributes: value }
        })
        updated += 1
      end
    end
    [readback!(client, version_id, expected), product_created, version_created, created, updated]
  end
end
