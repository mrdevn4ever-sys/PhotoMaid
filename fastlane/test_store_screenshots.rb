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
      review = File.join(root, "review")
      FileUtils.mkdir_p(review)
      contact = File.join(review, "RELEASE_1_0_2_CONTACT_SHEET.jpg")
      File.binwrite(contact, "synthetic fixture only")
      report_path = File.join(review, "RELEASE_1_0_2_FILE_AUDIT.json")
      audit = { "schema" => 2, "status" => "PASS", "source_index_sha256" => "a" * 64,
                "master_sha256" => "ab8f9d85dadfeeabd1a301f1c67aed5355644a86592eb94177911c96652a3ecf",
                "copy_bundle_sha256" => "9b7e42d973d9101413ae2e6765622e139a4142a517e0d23d9d60ce5a8aaa3a44",
                "locale_count" => 50, "file_count" => 500,
                "contact_sheet_sha256" => Digest::SHA256.file(contact).hexdigest,
                "independent_native_pixel_audit" => "PASS", "final_visual_qa" => "PASS",
                "locales" => expected.map do |locale, files|
                  { "locale" => locale, "status" => "PASS",
                    "files" => files.map do |row|
                      path = File.join(screenshots, locale, row[:name])
                      { "file" => row[:name], "sha256" => Digest::SHA256.file(path).hexdigest,
                        "size_bytes" => row[:bytes], "pixels" => [1320, 2868], "mode" => "RGB",
                        "native_source_sha256" => "b" * 64, "render_integrity" => "PASS",
                        "independent_audit" => "PASS", "visual" => "PASS" }
                    end }
                end }
      native_path = File.join(review, "RELEASE_1_0_2_NATIVE_AUDIT.json")
      visual_path = File.join(review, "RELEASE_1_0_2_VISUAL_REVIEW.json")
      native = { "schema" => 1, "status" => "PASS", "auditor_commit" => "c" * 40,
                 "auditor_sha256" => "a" * 64, "source_index_sha256" => "a" * 64,
                 "auditor_result" => GaleriQStoreScreenshots::AUDIT_MARKER,
                 "store_locale_count" => 50, "ui_language_count" => 45,
                 "png_count" => 500, "visual_qa" => "NOT RUN" }
      visual = { "schema" => 1, "status" => "PASS",
                 "source_index_sha256" => "a" * 64,
                 "contact_sheet_sha256" => audit["contact_sheet_sha256"],
                 "method" => "actual final pixels reviewed full-size and search-size",
                 "locales" => audit.fetch("locales").map do |row|
                   { "locale" => row.fetch("locale"), "status" => "PASS",
                     "files" => row.fetch("files").map do |file|
                       { "file" => file.fetch("file"), "sha256" => file.fetch("sha256"),
                         "status" => "PASS", "full_size" => "PASS", "search_size" => "PASS",
                         "native_ui_language" => "PASS", "not_clipped" => "PASS",
                         "policy_copy" => "PASS", "rtl_if_applicable" => "PASS" }
                     end }
                 end }
      File.write(native_path, JSON.pretty_generate(native))
      File.write(visual_path, JSON.pretty_generate(visual))
      audit["native_audit_evidence_sha256"] = Digest::SHA256.file(native_path).hexdigest
      audit["visual_review_evidence_sha256"] = Digest::SHA256.file(visual_path).hexdigest
      File.write(report_path, JSON.pretty_generate(audit))
      classifications = 0
      classify = lambda { |_path| classifications += 1; GaleriQStoreScreenshots::DISPLAY_TYPE }
      raise "synthetic preflight failed" unless GaleriQStoreScreenshots.preflight(
        root: screenshots, metadata: metadata, report: report_path, classify: classify
      ).length == 50 && classifications == 500
      audit["final_visual_qa"] = "NOT RUN"
      File.write(report_path, JSON.pretty_generate(audit))
      rejected("nicht freigegeben") { GaleriQStoreScreenshots.preflight(
        root: screenshots, metadata: metadata, report: report_path, classify: classify
      ) }
      audit["final_visual_qa"] = "PASS"
      File.write(report_path, JSON.pretty_generate(audit))
      File.binwrite(native_path, File.binread(native_path) + "tampered")
      rejected("Nachweise fehlen") { GaleriQStoreScreenshots.preflight(
        root: screenshots, metadata: metadata, report: report_path, classify: classify
      ) }
      File.write(native_path, JSON.pretty_generate(native))
      visual["locales"].first["files"].first["not_clipped"] = "NOT RUN"
      File.write(visual_path, JSON.pretty_generate(visual))
      audit["visual_review_evidence_sha256"] = Digest::SHA256.file(visual_path).hexdigest
      File.write(report_path, JSON.pretty_generate(audit))
      rejected("Sichtprüfung nicht an finale Pixel") { GaleriQStoreScreenshots.preflight(
        root: screenshots, metadata: metadata, report: report_path, classify: classify
      ) }
      visual["locales"].first["files"].first["not_clipped"] = "PASS"
      File.write(visual_path, JSON.pretty_generate(visual))
      audit["visual_review_evidence_sha256"] = Digest::SHA256.file(visual_path).hexdigest
      audit["locales"].first["files"].first["sha256"] = "f" * 64
      visual["locales"].first["files"].first["sha256"] = "f" * 64
      File.write(visual_path, JSON.pretty_generate(visual))
      audit["visual_review_evidence_sha256"] = Digest::SHA256.file(visual_path).hexdigest
      File.write(report_path, JSON.pretty_generate(audit))
      rejected("SHA/Größe") { GaleriQStoreScreenshots.preflight(
        root: screenshots, metadata: metadata, report: report_path, classify: classify
      ) }
      restored_sha = Digest::SHA256.file(File.join(screenshots, locales.first, names.first)).hexdigest
      audit["locales"].first["files"].first["sha256"] = restored_sha
      visual["locales"].first["files"].first["sha256"] = restored_sha
      File.write(visual_path, JSON.pretty_generate(visual))
      audit["visual_review_evidence_sha256"] = Digest::SHA256.file(visual_path).hexdigest
      File.write(report_path, JSON.pretty_generate(audit))
      rejected("iPhone 6,9") { GaleriQStoreScreenshots.preflight(
        root: screenshots, metadata: metadata, report: report_path, classify: ->(_path) { "OTHER" }
      ) }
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
