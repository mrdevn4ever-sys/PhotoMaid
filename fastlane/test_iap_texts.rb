# Offline-API-Doppelgänger: nie Credentials oder Netz. Mit `ruby fastlane/test_iap_texts.rb` starten.
require_relative "iap_texts"

# Auf einem normalen Runner den tatsächlichen generierten Markdown-Baum einlesen.
metadata = File.expand_path("../app-store/metadata", __dir__)
if File.file?(File.join(metadata, "iap-pro.md"))
  parsed = GaleriQIAPTexts.expected(metadata)
  raise "IAP parser: erwartete 50 Locales" unless parsed.length == 50
end

Response = Struct.new(:body) do
  def next_url = nil
end
App = Struct.new(:id)

class FakeApple
  attr_reader :products, :versions, :locales, :posts, :patches
  attr_accessor :bad_readback

  def initialize
    @products = []
    @versions = []
    @locales = {}
    @posts = []
    @patches = []
    @read_count = 0
    @bad_readback = false
  end

  def get(path)
    data = case path
           when "/v1/apps/app-1/inAppPurchasesV2?limit=200" then @products
           when "/v2/inAppPurchases/prod-1/versions?limit=200" then @versions
           when %r{\A/v1/inAppPurchaseVersions/(version-\d+)/localizations\?limit=200\z}
             @read_count += 1
             rows = @locales.fetch(Regexp.last_match(1), [])
             if @bad_readback && @read_count > 1 && !rows.empty?
               rows = Marshal.load(Marshal.dump(rows))
               rows.first["attributes"]["description"] = "stale value"
             end
             rows
           else raise "Unexpected fake GET: #{path}"
           end
    Response.new({ "data" => data })
  end

  def post(path, payload)
    @posts << path
    data = payload.fetch(:data)
    case path
    when "/v1/inAppPurchaseVersions"
      id = "version-#{@versions.length + 1}"
      @versions << { "id" => id, "attributes" => { "version" => @versions.length + 1, "state" => "PREPARE_FOR_SUBMISSION" } }
      @locales[id] = []
    when "/v2/inAppPurchaseLocalizations"
      locale = data.fetch(:attributes).fetch("locale")
      version = data.fetch(:relationships).fetch(:version).fetch(:data).fetch(:id)
      @locales.fetch(version) << { "id" => "loc-#{locale}", "attributes" => data.fetch(:attributes).dup }
    else raise "Unexpected fake POST: #{path}"
    end
  end

  def patch(path, payload)
    @patches << path
    id = payload.fetch(:data).fetch(:id)
    row = @locales.values.flatten.find { |entry| entry.fetch("id") == id }
    raise "Unknown localization" unless row
    row.fetch("attributes").merge!(payload.fetch(:data).fetch(:attributes))
  end
end

def assert(condition, message)
  raise message unless condition
end

# Nur die lokale Quelle wird für die Netzwerk-Tests ersetzt; der Generator wird separat per Python geprüft.
fixture = (1..50).to_h { |n| ["loc-#{n}", { "name" => "GaleriQ Pro", "description" => "No ads, unlimited deletes, vault folders without videos" }] }
GaleriQIAPTexts.singleton_class.define_method(:expected) { |_metadata| fixture }
app = App.new("app-1")
api = FakeApple.new

begin
  GaleriQIAPTexts.sync(client: api, app: app, metadata: "unused")
  raise "missing existing product was silently created"
rescue RuntimeError => error
  raise unless error.message.include?("bestehendes GaleriQ-Pro-Produkt nicht gefunden")
end
assert(api.posts.empty?, "missing product must not write")
api.products << { "id" => "prod-1", "attributes" => { "productId" => GaleriQIAPTexts::PRODUCT_ID, "inAppPurchaseType" => "NON_CONSUMABLE" } }

first = GaleriQIAPTexts.sync(client: api, app: app, metadata: "unused")
assert(first[0].include?("50/50") && first[1..] == [0, 1, 50, 0], "first run must create version/50 locales")
assert(api.posts.length == 51 && api.patches.empty?, "first run write count")

second = GaleriQIAPTexts.sync(client: api, app: app, metadata: "unused")
assert(second[1..] == [0, 0, 0, 0] && api.posts.length == 51 && api.patches.empty?, "idempotent run must not write")

api.locales.fetch("version-1").first.fetch("attributes")["description"] = "old"
third = GaleriQIAPTexts.sync(client: api, app: app, metadata: "unused")
assert(third[1..] == [0, 0, 0, 1] && api.patches.length == 1, "existing locale must be PATCHed once")

api.bad_readback = true
begin
  api.locales.fetch("version-1").first.fetch("attributes")["description"] = "old again"
  GaleriQIAPTexts.sync(client: api, app: app, metadata: "unused")
  raise "stale API readback was accepted"
rescue RuntimeError => error
  raise unless error.message.include?("IAP-Readback FAIL")
end
api.bad_readback = false

accepted = FakeApple.new
accepted.products << api.products.first.dup
accepted.versions << { "id" => "version-1", "attributes" => { "version" => 1, "state" => "ACCEPTED" } }
accepted.locales["version-1"] = fixture.map do |locale, value|
  { "id" => "old-#{locale}", "attributes" => value.merge("locale" => locale) }
end
next_draft = GaleriQIAPTexts.sync(client: accepted, app: app, metadata: "unused")
assert(next_draft[1..] == [0, 1, 50, 0] && accepted.versions.last.fetch("id") == "version-2",
       "matching metadata in an accepted version still needs a fresh reviewable draft")

pending = FakeApple.new
pending.products << api.products.first.dup
pending.versions << { "id" => "version-1", "attributes" => { "version" => 1, "state" => "WAITING_FOR_REVIEW" } }
begin
  GaleriQIAPTexts.sync(client: pending, app: app, metadata: "unused")
  raise "version in review was silently reused"
rescue RuntimeError => error
  raise unless error.message.include?("WAITING_FOR_REVIEW")
end
assert(pending.posts.empty?, "version in review must not be changed")

api.products.first.fetch("attributes")["inAppPurchaseType"] = "CONSUMABLE"
begin
  GaleriQIAPTexts.sync(client: api, app: app, metadata: "unused")
  raise "wrong product type was accepted"
rescue RuntimeError => error
  raise unless error.message.include?("falscher Produkttyp")
end

puts "IAP offline mock PASS: existing product only, draft/50 locales, accepted→new draft, pending blocked, idempotent, PATCH, stale readback rejected, type rejected"
"IAP offline mock PASS"
