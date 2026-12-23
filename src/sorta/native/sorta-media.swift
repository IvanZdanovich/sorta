// Long-running helper: one JSON request per stdin line, one JSON reply per stdout line.
// Uses only on-device Apple frameworks (Vision, PDFKit, AVFoundation, ImageIO).
import AVFoundation
import Foundation
import ImageIO
import PDFKit
import UniformTypeIdentifiers
import Vision

struct Failure: Error { let message: String; var damaged = false }

/// Sharpness of the sharpest tenth of the picture (so a soft background is fine), brightness 0-255,
/// and a 256-bit difference hash for finding near-identical pictures.
func measure(_ image: CGImage) -> [String: Any] {
    func gray(_ w: Int, _ h: Int) -> [Float] {
        var px = [UInt8](repeating: 0, count: w * h)
        px.withUnsafeMutableBytes { buf in
            let ctx = CGContext(data: buf.baseAddress, width: w, height: h, bitsPerComponent: 8, bytesPerRow: w,
                                space: CGColorSpaceCreateDeviceGray(), bitmapInfo: CGImageAlphaInfo.none.rawValue)
            ctx?.interpolationQuality = .high
            ctx?.draw(image, in: CGRect(x: 0, y: 0, width: w, height: h))
        }
        return px.map(Float.init)
    }
    let scale = min(1, 800 / Double(max(image.width, image.height)))
    let w = max(24, Int(Double(image.width) * scale)), h = max(24, Int(Double(image.height) * scale))
    let g = gray(w, h)
    var tiles: [Float] = []
    let tw = w / 8, th = h / 8
    for ty in 0..<8 { for tx in 0..<8 {
        var sum: Float = 0, sq: Float = 0, n: Float = 0
        for y in max(1, ty * th)..<min(h - 1, (ty + 1) * th) { for x in max(1, tx * tw)..<min(w - 1, (tx + 1) * tw) {
            let i = y * w + x, v = 4 * g[i] - g[i - 1] - g[i + 1] - g[i - w] - g[i + w]
            sum += v; sq += v * v; n += 1
        } }
        if n > 0 { tiles.append(sq / n - (sum / n) * (sum / n)) }
    } }
    tiles.sort()
    let d = gray(17, 16)
    var hash = ""
    for y in 0..<16 { for nib in 0..<4 {
        var v = 0
        for b in 0..<4 { let i = y * 17 + nib * 4 + b; v = v * 2 + (d[i] > d[i + 1] ? 1 : 0) }
        hash += String(v, radix: 16)
    } }
    return ["sharpness": Double(tiles[tiles.count * 9 / 10]).rounded(),
            "brightness": Double(g.reduce(0, +) / Float(g.count)).rounded(), "dhash": hash]
}

func jpeg(_ image: CGImage, max side: CGFloat, to path: String) {
    let url = URL(fileURLWithPath: path) as CFURL
    guard let out = CGImageDestinationCreateWithURL(url, UTType.jpeg.identifier as CFString, 1, nil) else { return }
    CGImageDestinationAddImage(out, image, [
        kCGImageDestinationImageMaxPixelSize: min(side, CGFloat(max(image.width, image.height))),  // never enlarge
        kCGImageDestinationLossyCompressionQuality: 0.8,
    ] as CFDictionary)
    CGImageDestinationFinalize(out)
}

func see(_ image: CGImage, fullOCR: Bool) -> (text: String, labels: [String]) {
    let ocr = VNRecognizeTextRequest()
    ocr.recognitionLevel = fullOCR ? .accurate : .fast
    ocr.automaticallyDetectsLanguage = true
    let classify = VNClassifyImageRequest()
    try? VNImageRequestHandler(cgImage: image).perform([ocr, classify])
    let text = (ocr.results ?? []).compactMap { $0.topCandidates(1).first }
        .filter { $0.confidence >= 0.3 }.map(\.string).joined(separator: "\n")
    let labels = (classify.results ?? []).filter { $0.confidence > 0.3 }.prefix(10).map(\.identifier)
    return (text, Array(labels))
}

func photo(_ url: URL, _ prefix: String) throws -> [String: Any] {
    guard let src = CGImageSourceCreateWithURL(url as CFURL, nil),
          let image = CGImageSourceCreateThumbnailAtIndex(src, 0, [
              kCGImageSourceCreateThumbnailFromImageAlways: true,
              kCGImageSourceCreateThumbnailWithTransform: true,
              kCGImageSourceThumbnailMaxPixelSize: 2400,
          ] as CFDictionary) else { throw Failure(message: "Image could not be decoded", damaged: true) }
    if CGImageSourceGetStatusAtIndex(src, 0) != .statusComplete {
        throw Failure(message: "Image file is incomplete", damaged: true)
    }
    let props = CGImageSourceCopyPropertiesAtIndex(src, 0, nil) as? [String: Any] ?? [:]
    let exif = props["{Exif}"] as? [String: Any] ?? [:]
    let tiff = props["{TIFF}"] as? [String: Any] ?? [:]
    let gps = props["{GPS}"] as? [String: Any] ?? [:]
    var meta: [String: Any] = [:]
    meta["width"] = props["PixelWidth"]
    meta["height"] = props["PixelHeight"]
    meta["captured"] = exif["DateTimeOriginal"] ?? exif["DateTimeDigitized"]
    let camera = [tiff["Make"], tiff["Model"]].compactMap { $0 as? String }.joined(separator: " ")
    if !camera.isEmpty { meta["camera"] = camera }
    if let lat = gps["Latitude"] as? Double, let lon = gps["Longitude"] as? Double {
        meta["lat"] = (gps["LatitudeRef"] as? String) == "S" ? -lat : lat
        meta["lon"] = (gps["LongitudeRef"] as? String) == "W" ? -lon : lon
    }
    meta.merge(measure(image)) { $1 }
    meta["people"] = countPeople(image)
    let seen = see(image, fullOCR: true)
    let out = prefix + ".jpg"
    jpeg(image, max: 896, to: out)
    return ["text": seen.text, "labels": seen.labels, "images": [out], "meta": meta]
}

func pdf(_ url: URL, _ prefix: String) throws -> [String: Any] {
    guard let doc = PDFDocument(url: url) else { throw Failure(message: "PDF could not be opened", damaged: true) }
    if doc.isLocked { throw Failure(message: "PDF is password protected") }
    var text = (0..<min(doc.pageCount, 50)).compactMap { doc.page(at: $0)?.string }.joined(separator: "\n")
    let scanned = text.filter { !$0.isWhitespace }.count < 40
    if scanned { text = "" }
    var images: [String] = []
    for i in 0..<min(doc.pageCount, scanned ? 5 : 1) {
        guard let page = doc.page(at: i) else { continue }
        let box = page.bounds(for: .cropBox)
        let scale = 2000 / max(box.width, box.height, 1)
        let size = NSSize(width: box.width * scale, height: box.height * scale)
        guard let image = page.thumbnail(of: size, for: .cropBox)
            .cgImage(forProposedRect: nil, context: nil, hints: nil) else { continue }
        if scanned { text += see(image, fullOCR: true).text + "\n" }
        if i == 0 {
            images.append(prefix + ".jpg")
            jpeg(image, max: 896, to: images[0])
        }
    }
    return ["text": text, "labels": [], "images": images,
            "meta": ["pages": doc.pageCount, "ocr": scanned]]
}

func video(_ url: URL, _ prefix: String) async throws -> [String: Any] {
    let asset = AVURLAsset(url: url)
    let seconds = try await asset.load(.duration).seconds
    guard seconds.isFinite, seconds > 0 else { throw Failure(message: "Video has no readable duration", damaged: true) }
    var meta: [String: Any] = ["seconds": (seconds * 10).rounded() / 10]
    if let item = try? await asset.load(.creationDate), let date = try? await item.load(.dateValue) {
        meta["captured"] = ISO8601DateFormatter().string(from: date)
    }
    let gen = AVAssetImageGenerator(asset: asset)
    gen.appliesPreferredTrackTransform = true
    gen.maximumSize = CGSize(width: 1280, height: 1280)
    var images: [String] = [], labels: [String] = [], lines: [String] = []
    var brightest = 0.0, people = 0
    for (i, part) in [0.1, 0.37, 0.63, 0.9].enumerated() {
        let time = CMTime(seconds: seconds * part, preferredTimescale: 600)
        guard let image = try? await gen.image(at: time).image else { continue }
        brightest = max(brightest, measure(image)["brightness"] as? Double ?? 0)
        people = max(people, countPeople(image))
        let seen = see(image, fullOCR: false)
        for label in seen.labels where !labels.contains(label) { labels.append(label) }
        for line in seen.text.split(separator: "\n").map(String.init) where !lines.contains(line) { lines.append(line) }
        let out = images.isEmpty ? prefix + ".jpg" : "\(prefix)-\(i).jpg"
        jpeg(image, max: 768, to: out)
        images.append(out)
    }
    if images.isEmpty { throw Failure(message: "No video frame could be decoded", damaged: true) }
    meta["brightness"] = brightest
    meta["people"] = people
    return ["text": lines.joined(separator: "\n"), "labels": labels, "images": images, "meta": meta]
}

/// People who matter in the picture: faces at least a third as tall as the largest one, not specks in a crowd.
func countPeople(_ image: CGImage) -> Int {
    let request = VNDetectFaceRectanglesRequest()
    try? VNImageRequestHandler(cgImage: image).perform([request])
    let heights = (request.results ?? []).filter { $0.confidence > 0.6 }.map(\.boundingBox.height).filter { $0 > 0.04 }
    return heights.filter { $0 > (heights.max() ?? 0) / 3 }.count
}

/// Larger upright pictures for face detection: the photo itself or four video frames.
func stills(_ url: URL, _ prefix: String, isVideo: Bool) async throws -> [String: Any] {
    var images: [String] = []
    func add(_ image: CGImage) {
        images.append("\(prefix)-face\(images.count).jpg")
        jpeg(image, max: 1600, to: images[images.count - 1])
    }
    if isVideo {
        let asset = AVURLAsset(url: url)
        let seconds = try await asset.load(.duration).seconds
        let gen = AVAssetImageGenerator(asset: asset)
        gen.appliesPreferredTrackTransform = true
        for part in [0.1, 0.37, 0.63, 0.9] {
            if let image = try? await gen.image(at: CMTime(seconds: seconds * part, preferredTimescale: 600)).image { add(image) }
        }
    } else if let src = CGImageSourceCreateWithURL(url as CFURL, nil),
              let image = CGImageSourceCreateThumbnailAtIndex(src, 0, [
                  kCGImageSourceCreateThumbnailFromImageAlways: true,
                  kCGImageSourceCreateThumbnailWithTransform: true,
                  kCGImageSourceThumbnailMaxPixelSize: 1600,
              ] as CFDictionary) { add(image) }
    if images.isEmpty { throw Failure(message: "Picture could not be decoded") }
    return ["text": "", "labels": [], "images": images, "meta": [:]]
}

while let line = readLine() {
    var reply: [String: Any]
    do {
        guard let req = try JSONSerialization.jsonObject(with: Data(line.utf8)) as? [String: String],
              let path = req["path"], let prefix = req["prefix"] else { throw Failure(message: "Bad request") }
        let url = URL(fileURLWithPath: path)
        switch req["mode"] {
        case "photo": reply = try photo(url, prefix)
        case "pdf": reply = try pdf(url, prefix)
        case "video": reply = try await video(url, prefix)
        case "photo-stills": reply = try await stills(url, prefix, isVideo: false)
        case "video-stills": reply = try await stills(url, prefix, isVideo: true)
        default: throw Failure(message: "Unknown mode")
        }
    } catch {
        reply = ["error": (error as? Failure)?.message ?? error.localizedDescription,
                 "damaged": (error as? Failure)?.damaged ?? false]
    }
    let data = try JSONSerialization.data(withJSONObject: reply)
    FileHandle.standardOutput.write(data + Data("\n".utf8))
}
