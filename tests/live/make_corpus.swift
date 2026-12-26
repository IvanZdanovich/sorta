// Writes a small, entirely invented set of files for the live test. Usage: make_corpus <folder>
// Photos of real subjects come from pictures that ship with macOS; they are read here, never committed.
import AppKit
import AVFoundation
import ImageIO
import PDFKit
import UniformTypeIdentifiers

let out = URL(fileURLWithPath: CommandLine.arguments[1])
func file(_ name: String) -> URL { out.appendingPathComponent(name) }

func page(_ text: String, _ width: Int, _ height: Int, font: CGFloat) -> CGImage {
    let ctx = CGContext(data: nil, width: width, height: height, bitsPerComponent: 8, bytesPerRow: 0,
                        space: CGColorSpace(name: CGColorSpace.sRGB)!,
                        bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
    draw(text, ctx, CGSize(width: width, height: height), font)
    return ctx.makeImage()!
}

func draw(_ text: String, _ ctx: CGContext, _ size: CGSize, _ font: CGFloat) {
    ctx.setFillColor(.white)
    ctx.fill(CGRect(origin: .zero, size: size))
    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.current = NSGraphicsContext(cgContext: ctx, flipped: false)
    let margin = size.width * 0.08
    (text as NSString).draw(in: CGRect(x: margin, y: margin, width: size.width - 2 * margin, height: size.height - 2 * margin),
                            withAttributes: [.font: NSFont.systemFont(ofSize: font), .foregroundColor: NSColor.black])
    NSGraphicsContext.restoreGraphicsState()
}

func pdf(_ name: String, options: [CFString: Any] = [:], _ body: (CGContext, CGSize) -> Void) {
    var box = CGRect(x: 0, y: 0, width: 595, height: 842)
    let ctx = CGContext(file(name) as CFURL, mediaBox: &box, options as CFDictionary)!
    ctx.beginPDFPage(nil)
    body(ctx, box.size)
    ctx.endPDFPage()
    ctx.closePDF()
}

func save(_ image: CGImage, _ name: String, _ props: [CFString: Any] = [:]) {
    let dest = CGImageDestinationCreateWithURL(file(name) as CFURL, UTType.jpeg.identifier as CFString, 1, nil)!
    CGImageDestinationAddImage(dest, image, props as CFDictionary)
    precondition(CGImageDestinationFinalize(dest), "could not write \(name)")
}

func load(_ path: String) -> CGImage {
    let src = CGImageSourceCreateWithURL(URL(fileURLWithPath: path) as CFURL, nil)!
    return CGImageSourceCreateThumbnailAtIndex(src, 0, [
        kCGImageSourceCreateThumbnailFromImageAlways: true, kCGImageSourceThumbnailMaxPixelSize: 1600] as CFDictionary)!
}

let invoice = """
Northwind Power
Electricity invoice no. 40217

Invoice date: 2024-03-14
Customer: Jane Example, 5 Hill Road
Billing period: February 2024
Consumption: 312 kWh

Amount due: 84.20 EUR
Please pay by 2024-04-14
"""
pdf("scan0001.pdf") { draw(invoice, $0, $1, 16) }
pdf("locked.pdf", options: [kCGPDFContextUserPassword: "secret", kCGPDFContextOwnerPassword: "secret"]) { draw(invoice + "\nCopy", $0, $1, 16) }

let receipt = """
GREEN LEAF GROCERY
Receipt

2023-11-05  14:32
Bread        2.40
Apples       3.10
Coffee       7.90
TOTAL       13.40
Paid by card
Thank you for your purchase
"""
let scan = page(receipt, 1240, 1754, font: 44)
pdf("scan0002.pdf") { $0.draw(scan, in: CGRect(origin: .zero, size: $1)) }  // pixels only: needs OCR

save(load("/Library/User Pictures/Animals/Zebra.heic"), "IMG_0001.jpg", [
    kCGImagePropertyExifDictionary: [kCGImagePropertyExifDateTimeOriginal: "2022:07:19 10:20:30"],
    kCGImagePropertyTIFFDictionary: [kCGImagePropertyTIFFMake: "Example", kCGImagePropertyTIFFModel: "Cam 1"],
    kCGImagePropertyGPSDictionary: [
        kCGImagePropertyGPSLatitude: 33.5, kCGImagePropertyGPSLatitudeRef: "S",
        kCGImagePropertyGPSLongitude: 18.25, kCGImagePropertyGPSLongitudeRef: "E"],
])
save(page(receipt.replacingOccurrences(of: "GREEN LEAF GROCERY", with: "HARBOUR BOOKSHOP"), 1000, 1400, font: 40), "IMG_0002.jpg", [
    kCGImagePropertyExifDictionary: [kCGImagePropertyExifDateTimeOriginal: "2024:01:09 09:00:00"]])

try Data("%PDF-1.7\nthis is not a pdf".utf8).write(to: file("damaged.pdf"))

// Four seconds of a slowly moving photo, with the creation date a camera would write.
let still = load("/Library/User Pictures/Animals/Penguin.heic")
let writer = try AVAssetWriter(outputURL: file("clip.mov"), fileType: .mov)
let created = AVMutableMetadataItem()
created.identifier = .quickTimeMetadataCreationDate
created.value = "2021-12-24T12:00:00+0000" as NSString
writer.metadata = [created]
let (w, h) = (640, 480)
let input = AVAssetWriterInput(mediaType: .video, outputSettings: [
    AVVideoCodecKey: AVVideoCodecType.h264, AVVideoWidthKey: w, AVVideoHeightKey: h])
let adaptor = AVAssetWriterInputPixelBufferAdaptor(assetWriterInput: input, sourcePixelBufferAttributes: [
    kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32ARGB,
    kCVPixelBufferWidthKey as String: w, kCVPixelBufferHeightKey as String: h])
writer.add(input)
precondition(writer.startWriting())
writer.startSession(atSourceTime: .zero)
for n in 0..<40 {
    while !input.isReadyForMoreMediaData { try await Task.sleep(nanoseconds: 5_000_000) }
    var made: CVPixelBuffer?
    CVPixelBufferPoolCreatePixelBuffer(nil, adaptor.pixelBufferPool!, &made)
    let buffer = made!
    CVPixelBufferLockBaseAddress(buffer, [])
    let ctx = CGContext(data: CVPixelBufferGetBaseAddress(buffer), width: w, height: h, bitsPerComponent: 8,
                        bytesPerRow: CVPixelBufferGetBytesPerRow(buffer), space: CGColorSpaceCreateDeviceRGB(),
                        bitmapInfo: CGImageAlphaInfo.noneSkipFirst.rawValue)!
    let side = Double(w) + Double(n) * 2
    ctx.draw(still, in: CGRect(x: (Double(w) - side) / 2, y: (Double(h) - side) / 2, width: side, height: side))
    CVPixelBufferUnlockBaseAddress(buffer, [])
    adaptor.append(buffer, withPresentationTime: CMTime(value: Int64(n), timescale: 10))
}
input.markAsFinished()
await writer.finishWriting()
precondition(writer.status == .completed, "video: \(String(describing: writer.error))")
