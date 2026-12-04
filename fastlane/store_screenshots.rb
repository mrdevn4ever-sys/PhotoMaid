# frozen_string_literal: true
# Offline screenshot preflight and independent ASC readback. No API writes here.
require "digest"
require "json"
require "set"
require "zlib"

module GaleriQStoreScreenshots
  VERSION = "1.0.2"
  DISPLAY_TYPE = "APP_IPHONE_67"
  WIDTH = 1320
  HEIGHT = 2868
  NAMES = (1..10).map { |n| format("%02d.png", n) }.freeze
  PNG_SIGNATURE = "\x89PNG\r\n\x1a\n".b.freeze
  AUDIT_MARKER = "LOCALIZED_TECHNICAL_PASS 50 Store locales, 45 UI languages, " \
                 "500 PNG native-pixel/ICC/hash-bound checks; VISUAL_NOT_RUN"

  def self.png_dimensions(path)
    header = File.binread(path, 33)
    raise "#{path}: PNG/IHDR fehlt" unless header.bytesize == 33 &&
                                              header.start_with?(PNG_SIGNATURE) &&
                                              header.byteslice(8, 4).unpack1("N") == 13 &&
                                              header.byteslice(12, 4) == "IHDR"
    raise "#{path}: IHDR-CRC fehlerhaft" unless Zlib.crc32(header.byteslice(12, 17)) ==
                                               header.byteslice(29, 4).unpack1("N")
    width, height, depth, color, compression, filter, interlace = header.byteslice(16, 13).unpack("NNCCCCC")
    raise "#{path}: kein 8-bit RGB-PNG" unless [depth, color, compression, filter, interlace] == [8, 2, 0, 0, 0]
    raise "#{path}: falsche Abmessung #{width}x#{height}" unless [width, height] == [WIDTH, HEIGHT]
    seen_end = false
    File.open(path, "rb") do |file|
      file.seek(33)
      loop do
        chunk = file.read(8)
        raise "#{path}: PNG abgeschnitten" unless chunk && chunk.bytesize == 8
        length, type = chunk.unpack("NA4")
        raise "#{path}: Alpha-Transparenz (tRNS)" if type == "tRNS"
        raise "#{path}: unplausibler PNG-Chunk" if length > File.size(path)
        file.seek(length + 4, IO::SEEK_CUR)
        if type == "IEND"
          seen_end = true
          break
        end
      end
    end
    raise "#{path}: IEND fehlt" unless seen_end
    [width, height]
  end

  def self.expected(root:, metadata:)
    raise "Screenshot-Pfad fehlt" unless File.directory?(root)
    locale_names = Dir.children(metadata).select { |n| File.directory?(File.join(metadata, n)) }.sort
    raise "Metadaten: exakt 50 Sprachen erwartet" unless locale_names.length == 50
    image_locales = Dir.children(root).select { |n| File.directory?(File.join(root, n)) }.sort
    raise "Screenshot-Locales stimmen nicht mit Metadaten überein" unless image_locales == locale_names
    locale_names.to_h do |locale|
      folder = File.join(root, locale)
      files = Dir.children(folder).sort
      raise "#{locale}: exakt 01.png–10.png erwartet" unless files == NAMES
      records = files.map do |name|
        path = File.join(folder, name)
        png_dimensions(path)
        { name: name, bytes: File.size(path), checksum: Digest::MD5.file(path).hexdigest,
          width: WIDTH, height: HEIGHT }
      end
      [locale, records]
    end
  end

  # Fail closed before any ASC authentication. The staging receipt starts with
  # NOT RUN for independent native auditing and human visual review; neither
  # synthetic fixtures nor a green build can upgrade those gates implicitly.
  def self.verify_release_audit(root:, report:, expected:)
    receipt = JSON.parse(File.read(report))
    raise "Release-Dateiaudit nicht freigegeben" unless receipt.fetch("schema") == 2 &&
      receipt.fetch("status") == "PASS" &&
      %w[independent_native_pixel_audit final_visual_qa].all? { |k| receipt.fetch(k) == "PASS" } &&
      receipt.fetch("locale_count") == 50 && receipt.fetch("file_count") == 500
    raise "Release-Dateiaudit ohne bindenden Renderer-Index" unless
      receipt.fetch("source_index_sha256").match?(/\A[0-9a-f]{64}\z/) &&
      receipt.fetch("master_sha256") == "ab8f9d85dadfeeabd1a301f1c67aed5355644a86592eb94177911c96652a3ecf" &&
      receipt.fetch("copy_bundle_sha256") == "9b7e42d973d9101413ae2e6765622e139a4142a517e0d23d9d60ce5a8aaa3a44"
    contact = File.join(File.dirname(report), "RELEASE_1_0_2_CONTACT_SHEET.jpg")
    raise "Kontaktbogen-Hash stimmt nicht" unless Digest::SHA256.file(contact).hexdigest ==
      receipt.fetch("contact_sheet_sha256")
    directory = File.dirname(report)
    native_path = File.join(directory, "RELEASE_1_0_2_NATIVE_AUDIT.json")
    visual_path = File.join(directory, "RELEASE_1_0_2_VISUAL_REVIEW.json")
    raise "Unabhängige/visuelle Nachweise fehlen oder weichen ab" unless
      Digest::SHA256.file(native_path).hexdigest == receipt.fetch("native_audit_evidence_sha256") &&
      Digest::SHA256.file(visual_path).hexdigest == receipt.fetch("visual_review_evidence_sha256")
    native = JSON.parse(File.read(native_path))
    visual = JSON.parse(File.read(visual_path))
    raise "Unabhängiger Auditor nicht an 50×10 PNG/Renderer-Index gebunden" unless
      native.fetch("schema") == 1 && native.fetch("status") == "PASS" &&
      native.fetch("auditor_result") == AUDIT_MARKER &&
      native.fetch("auditor_commit").match?(/\A[0-9a-f]{40}\z/) &&
      native.fetch("auditor_sha256").match?(/\A[0-9a-f]{64}\z/) &&
      native.fetch("source_index_sha256") == receipt.fetch("source_index_sha256") &&
      native.fetch("store_locale_count") == 50 && native.fetch("ui_language_count") == 45 &&
      native.fetch("png_count") == 500 && native.fetch("visual_qa") == "NOT RUN"
    raise "Sichtprüfung fehlt oder ist nicht an 50×10 PNG gebunden" unless
      visual.fetch("schema") == 1 && visual.fetch("status") == "PASS" &&
      visual.fetch("method") == "actual final pixels reviewed full-size and search-size" &&
      visual.fetch("source_index_sha256") == receipt.fetch("source_index_sha256") &&
      visual.fetch("contact_sheet_sha256") == receipt.fetch("contact_sheet_sha256") &&
      visual.fetch("locales").is_a?(Array) && visual.fetch("locales").length == 50
    reviews = visual.fetch("locales").to_h { |row| [row.fetch("locale"), row] }
    raise "Sichtprüfungs-Locales weichen ab" unless reviews.keys.sort == expected.keys.sort
    locales = receipt.fetch("locales")
    raise "Dateiaudit enthält nicht die 50 Soll-Locales" unless
      locales.is_a?(Array) && locales.map { |r| r.fetch("locale") }.sort == expected.keys.sort
    locales.each do |row|
      locale = row.fetch("locale")
      raise "#{locale}: unabhängige/visuelle Locale-Abnahme fehlt" unless row.fetch("status") == "PASS"
      files = row.fetch("files")
      review = reviews.fetch(locale)
      decisions = review.fetch("files")
      raise "#{locale}: falsche 01–10-Folgen oder Sichtprüfungsdateien" unless
        files.is_a?(Array) && files.map { |entry| entry.fetch("file") } == NAMES &&
        review.fetch("status") == "PASS" && decisions.is_a?(Array) &&
        decisions.map { |entry| entry.fetch("file") } == NAMES
      files.zip(decisions).each do |entry, decision|
        raise "#{locale}/#{entry['file']}: Sichtprüfung nicht an finale Pixel gebunden" unless
          decision.fetch("sha256") == entry.fetch("sha256") &&
          %w[status full_size search_size native_ui_language not_clipped policy_copy rtl_if_applicable].all? { |key|
            decision.fetch(key) == "PASS"
          }
      end
      files.zip(expected.fetch(locale)).each do |entry, intended|
        path = File.join(root, locale, entry.fetch("file"))
        raise "#{locale}/#{entry['file']}: Pixel-/Visual-Abnahme fehlt" unless
          %w[render_integrity independent_audit visual].all? { |key| entry.fetch(key) == "PASS" }
        raise "#{locale}/#{entry['file']}: fehlende gebundene Native-Quelle" unless
          entry.fetch("native_source_sha256").match?(/\A[0-9a-f]{64}\z/)
        raise "#{locale}/#{entry['file']}: Dateiaudit/SHA/Größe weicht ab" unless
          entry.fetch("sha256") == Digest::SHA256.file(path).hexdigest &&
          entry.fetch("size_bytes") == intended.fetch(:bytes) &&
          entry.fetch("pixels") == [WIDTH, HEIGHT] && entry.fetch("mode") == "RGB"
      end
    end
    true
  end

  def self.preflight(root:, metadata:, report:, classify:)
    expected = expected(root: root, metadata: metadata)
    verify_release_audit(root: root, report: report, expected: expected)
    expected.each do |locale, rows|
      rows.each do |row|
        path = File.join(root, locale, row.fetch(:name))
        actual = classify.call(path)
        raise "#{locale}/#{row[:name]}: deliver erkennt nicht iPhone 6,9″ (#{actual.inspect})" unless
          actual == DISPLAY_TYPE
      end
    end
    expected
  end

  # Auditable before/after inventory; no opaque Apple IDs or credentials.
  def self.snapshot(version:, fetch_set:)
    { "version" => version.version_string,
      "locales" => version.get_app_store_version_localizations.sort_by(&:locale).to_h do |localization|
        sets = localization.get_app_screenshot_sets(includes: "appScreenshots")
        [localization.locale, sets.sort_by(&:screenshot_display_type).to_h do |row|
          fresh = fetch_set.call(row.id)
          [row.screenshot_display_type, fresh.app_screenshots.map do |shot|
            { "file_name" => shot.file_name, "file_size" => shot.file_size,
              "checksum" => shot.source_file_checksum,
              "width" => (shot.image_asset || {})["width"],
              "height" => (shot.image_asset || {})["height"],
              "complete" => shot.complete? }
          end]
        end]
      end }
  end

  # fetch_set always makes a new Apple API read, not the upload action's in-memory set.
  def self.verify_readback(expected:, version:, fetch_set:)
    raise "App-Store-Version nicht 1.0.2" unless version.version_string == VERSION
    localizations = version.get_app_store_version_localizations
    locales = localizations.map(&:locale)
    raise "App-Store-Lokalisierungen nicht exakt 50/eindeutig" unless locales.sort == expected.keys.sort &&
                                                                 locales.uniq.length == 50
    localizations.each do |localization|
      sets = localization.get_app_screenshot_sets(includes: "appScreenshots")
      target = sets.select { |s| s.screenshot_display_type == DISPLAY_TYPE }
      raise "#{localization.locale}: erwarteter iPhone-6.9-Satz fehlt/mehrfach" unless target.length == 1
      sets.reject { |s| s.screenshot_display_type == DISPLAY_TYPE }.each do |other|
        fresh = fetch_set.call(other.id)
        raise "#{localization.locale}: zusätzliche Bilder in anderem Gerätetyp" unless fresh.app_screenshots.empty?
      end
      set = fetch_set.call(target.first.id)
      raise "#{localization.locale}: falscher Screenshot-Satz" unless set.screenshot_display_type == DISPLAY_TYPE
      screenshots = set.app_screenshots
      raise "#{localization.locale}: erwartet 10 Bilder" unless screenshots.length == 10
      screenshots.zip(expected.fetch(localization.locale)).each do |actual, intended|
        asset = actual.image_asset || {}
        matched = actual.file_name == intended.fetch(:name) &&
                  actual.complete? &&
                  actual.file_size.to_i == intended.fetch(:bytes) &&
                  actual.source_file_checksum.to_s.downcase == intended.fetch(:checksum) &&
                  asset["width"] == intended.fetch(:width) &&
                  asset["height"] == intended.fetch(:height)
        raise "#{localization.locale}: Screenshot-Reihenfolge/Inhalt/Größe stimmt nicht" unless matched
      end
    end
    true
  end
end

# `ruby fastlane/store_screenshots.rb`: actual 500-file preflight, read-only.
# Use deliver's own device classifier, not an inferred device-group label.
if $PROGRAM_NAME == __FILE__
  require "deliver/app_screenshot"
  project_root = File.expand_path("..", __dir__)
  root = File.join(project_root, "app-store/screenshots")
  expected = GaleriQStoreScreenshots.preflight(
    root: root,
    metadata: File.join(project_root, "app-store/metadata"),
    report: File.join(project_root, "docs/review/RELEASE_1_0_2_FILE_AUDIT.json"),
    classify: Deliver::AppScreenshot.method(:calculate_display_type)
  )
  puts "Screenshot-Preflight PASS: #{expected.length} Locales × #{GaleriQStoreScreenshots::NAMES.length} PNG; " \
       "1320×2868, RGB ohne Alpha, 01–10, deliver iPhone 6,9″"
end
