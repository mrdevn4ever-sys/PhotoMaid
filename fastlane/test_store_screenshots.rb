# frozen_string_literal: true
# Offline-only test doubles, no Apple credentials, no network and no upload.
require "tmpdir"
require "fileutils"
require "zlib"
require_relative "store_screenshots"

module ScreenshotTest
  Set = Struct.new(:id, :screenshot_display_type, :app_screenshots)
  Shot = Struct.new(:file_name, :file_size, :source_file_checksum, :image_asset, :complete) do
    def complete? = complete
  end
  Localization = Struct.new(:locale, :sets) do
    def get_app_screenshot_sets(includes:)
      raise "relationship not requested" unless includes == "appScreenshots"
      sets
    end
  end
  Version = Struct.new(:version_string, :localizations) do
    def get_app_store_version_localizations = localizations
  end

  def self.chunk(type, data)
    [data.bytesize].pack("N") + type + data + [Zlib.crc32(type + data)].pack("N")
  end

  def self.png(index)
    width = GaleriQStoreScreenshots::WIDTH
    height = GaleriQStoreScreenshots::HEIGHT
    ihdr = [width, height, 8, 2, 0, 0, 0].pack("NNCCCCC")
    scanline = "\0".b + "\x40\x80\xc0".b * width
    pixels = Zlib::Deflate.deflate(scanline * height)
    GaleriQStoreScreenshots::PNG_SIGNATURE + chunk("IHDR", ihdr) +
      chunk("tEXt", "number\0#{index}".b) + chunk("IDAT", pixels) + chunk("IEND", "".b)
  end

  def self.rejected(phrase)
    begin
      yield
    rescue StandardError => error
      raise "unexpected rejection #{error.message.inspect}" unless error.message.include?(phrase)
      return
    end
    raise "did not reject: #{phrase}"
  end

  def self.test
    Dir.mktmpdir("galeriq-screenshot-contract-") do |root|
      metadata = File.join(root, "metadata")
      screenshots = File.join(root, "screenshots")
      FileUtils.mkdir_p(metadata)
      FileUtils.mkdir_p(screenshots)
      names = GaleriQStoreScreenshots::NAMES
      images = names.each_with_index.to_h { |name, n| [name, png(n)] }
      locales = (1..50).map { |n| format("locale-%02d", n) }
      locales.each do |locale|
        FileUtils.mkdir_p(File.join(metadata, locale))
        folder = File.join(screenshots, locale)
        FileUtils.mkdir_p(folder)
        images.each { |name, bytes| File.binwrite(File.join(folder, name), bytes) }
      end
      expected = GaleriQStoreScreenshots.expected(root: screenshots, metadata: metadata)
      raise "fixture mismatch" unless expected.length == 50 && expected.values.all? { |rows| rows.length == 10 }
      sets = {}
      locs = locales.map do |locale|
        shots = expected.fetch(locale).map do |row|
          Shot.new(row[:name], row[:bytes], row[:checksum],
                   { "width" => row[:width], "height" => row[:height] }, true)
        end
        set = Set.new("set-#{locale}", GaleriQStoreScreenshots::DISPLAY_TYPE, shots)
        sets[set.id] = set
        Localization.new(locale, [set])
      end
      version = Version.new("1.0.2", locs)
      fetches = []
      fetch = lambda { |id| fetches << id; sets.fetch(id) }
      before = GaleriQStoreScreenshots.snapshot(version: version, fetch_set: fetch)
      raise "before/after inventory mismatch" unless before.fetch("version") == "1.0.2" &&
                                                      before.fetch("locales").length == 50 &&
                                                      before.fetch("locales").values.all? { |groups| groups.fetch("APP_IPHONE_67").length == 10 }
      fetches.clear
      raise "valid readback failed" unless GaleriQStoreScreenshots.verify_readback(
        expected: expected, version: version, fetch_set: fetch
      )
      raise "not freshly fetched for every locale" unless fetches.length == 50
      first = sets.fetch(locs.first.sets.first.id)
      first.app_screenshots.reverse!
      rejected("Reihenfolge") { GaleriQStoreScreenshots.verify_readback(expected: expected, version: version, fetch_set: fetch) }
      first.app_screenshots.reverse!
      first.app_screenshots.first.image_asset["width"] = 1
      rejected("Größe") { GaleriQStoreScreenshots.verify_readback(expected: expected, version: version, fetch_set: fetch) }
      first.app_screenshots.first.image_asset["width"] = GaleriQStoreScreenshots::WIDTH
      first.app_screenshots.first.complete = false
      rejected("Inhalt") { GaleriQStoreScreenshots.verify_readback(expected: expected, version: version, fetch_set: fetch) }
      first.app_screenshots.first.complete = true
      first.app_screenshots.first.source_file_checksum = "stale"
      rejected("Inhalt") { GaleriQStoreScreenshots.verify_readback(expected: expected, version: version, fetch_set: fetch) }
      first.app_screenshots.first.source_file_checksum = expected.fetch(locs.first.locale).first[:checksum]
      rejected("nicht exakt 50") { GaleriQStoreScreenshots.verify_readback(
        expected: expected, version: Version.new("1.0.2", locs.drop(1)), fetch_set: fetch
      ) }
      one = File.join(screenshots, locs.first.locale, names.first)
      before = File.binread(one)
      File.binwrite(one, before.sub("IEND", "tRNS"))
      rejected("Alpha-Transparenz") { GaleriQStoreScreenshots.expected(root: screenshots, metadata: metadata) }
      File.binwrite(one, before)
      File.delete(one)
      rejected("01.png–10.png") { GaleriQStoreScreenshots.expected(root: screenshots, metadata: metadata) }
    end
    puts "Screenshot-Upload offline PASS: 50x10 RGB-PNG, frischer Readback, Ordnung/Größe/Status/Checksumme, Negativkontrollen"
  end
end

ScreenshotTest.test
