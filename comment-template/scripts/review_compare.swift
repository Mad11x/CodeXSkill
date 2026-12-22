import AppKit
import AVFoundation
import ImageIO
import UniformTypeIdentifiers

// Keep the evidence separate from the proposed design. All crop coordinates
// are pixels from the top-left of the display-oriented input.
enum ReviewError: Error { case invalid(String) }
let usage = """
review_compare capture INPUT SECONDS_OR_DASH OUTPUT.png [X Y WIDTH HEIGHT]
review_compare pair BEFORE.png AFTER.png OUTPUT.png
"""
func fail(_ message: String) -> ReviewError { .invalid(message) }

func still(_ path: String) throws -> CGImage {
    guard let source = CGImageSourceCreateWithURL(URL(fileURLWithPath: path) as CFURL, nil),
          let props = CGImageSourceCopyPropertiesAtIndex(source, 0, nil) as? [CFString: Any],
          let w = props[kCGImagePropertyPixelWidth] as? Int,
          let h = props[kCGImagePropertyPixelHeight] as? Int else { throw fail("Cannot read image: " + path) }
    if (props[kCGImagePropertyOrientation] as? Int ?? 1) == 1,
       let image = CGImageSourceCreateImageAtIndex(source, 0, nil) { return image }
    let options: [CFString: Any] = [kCGImageSourceCreateThumbnailFromImageAlways: true,
                                   kCGImageSourceCreateThumbnailWithTransform: true,
                                   kCGImageSourceThumbnailMaxPixelSize: max(w, h)]
    guard let image = CGImageSourceCreateThumbnailAtIndex(source, 0, options as CFDictionary)
    else { throw fail("Cannot orient image") }
    return image
}

func capture(_ path: String, _ time: String, _ crop: [String]) async throws -> CGImage {
    let source: CGImage
    if time == "-" {
        source = try still(path)
    } else {
        guard let seconds = Double(time), seconds.isFinite, seconds >= 0 else { throw fail("Invalid video time") }
        let asset = AVURLAsset(url: URL(fileURLWithPath: path))
        let reader = AVAssetImageGenerator(asset: asset)
        reader.appliesPreferredTrackTransform = true
        reader.requestedTimeToleranceBefore = .zero
        reader.requestedTimeToleranceAfter = .zero
        let frame = try await reader.image(at: CMTime(seconds: seconds, preferredTimescale: 60000))
        source = frame.image
        print("Frame time (s):", frame.actualTime.seconds)
    }
    print("Source pixels:", source.width, source.height)
    if crop.isEmpty { return source }
    let n = crop.compactMap { Int($0) }
    guard n.count == 4, n[0] >= 0, n[1] >= 0, n[2] > 0, n[3] > 0,
          n[0] <= source.width - n[2], n[1] <= source.height - n[3],
          let result = source.cropping(to: CGRect(x: n[0], y: n[1], width: n[2], height: n[3]))
    else { throw fail("Crop must fit inside the source") }
    return result
}

@MainActor func pair(_ left: CGImage, _ right: CGImage) throws -> CGImage {
    // Use the same display width and preserve each image's aspect ratio.
    let width = min(max(left.width, 540), 1600)
    func height(_ image: CGImage) -> Int {
        max(1, Int((Double(width) * Double(image.height) / Double(image.width)).rounded()))
    }
    let heights = [height(left), height(right)]
    let margin = max(20, width / 28), header = margin * 3
    let w = 2 * width + 3 * margin, h = max(heights[0], heights[1]) + header + margin
    guard h <= 12000, let ctx = CGContext(data: nil, width: w, height: h, bitsPerComponent: 8,
        bytesPerRow: 0, space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)
    else { throw fail("Use a smaller, more focused crop") }
    ctx.setFillColor(CGColor(gray: 1, alpha: 1))
    ctx.fill(CGRect(x: 0, y: 0, width: w, height: h))
    ctx.interpolationQuality = .high
    NSGraphicsContext.saveGraphicsState()
    defer { NSGraphicsContext.restoreGraphicsState() }
    NSGraphicsContext.current = NSGraphicsContext(cgContext: ctx, flipped: false)
    let font = NSFont.systemFont(ofSize: CGFloat(margin) * 1.1, weight: .semibold)
    for (i, image) in [left, right].enumerated() {
        let x = margin + i * (width + margin)
        let label = (i == 0 ? "Before" : "After") as NSString
        let color = i == 0 ? NSColor(white: 0.23, alpha: 1) :
            NSColor(srgbRed: 0.0, green: 0.39, blue: 0.33, alpha: 1)
        let attrs: [NSAttributedString.Key: Any] = [.font: font, .foregroundColor: color]
        let size = label.size(withAttributes: attrs)
        label.draw(at: CGPoint(x: CGFloat(x) + (CGFloat(width) - size.width) / 2,
                               y: CGFloat(h) - (CGFloat(header) + size.height) / 2), withAttributes: attrs)
        ctx.draw(image, in: CGRect(x: x, y: h - header - heights[i], width: width, height: heights[i]))
    }
    ctx.setFillColor(CGColor(gray: 0.85, alpha: 1))
    ctx.fill(CGRect(x: w / 2, y: margin, width: 1, height: h - 2 * margin))
    guard let image = ctx.makeImage() else { throw fail("Cannot render comparison") }
    return image
}

func save(_ image: CGImage, _ path: String) throws {
    let data = NSMutableData()
    guard path.lowercased().hasSuffix(".png"),
          let dest = CGImageDestinationCreateWithData(data, UTType.png.identifier as CFString, 1, nil)
    else { throw fail("Use a PNG output path") }
    CGImageDestinationAddImage(dest, image, nil)
    guard CGImageDestinationFinalize(dest) else { throw fail("PNG encoding failed") }
    try (data as Data).write(to: URL(fileURLWithPath: path), options: .withoutOverwriting)
}

let args = Array(CommandLine.arguments.dropFirst())
do {
    switch (args.first, args.count) {
    case ("capture", 4), ("capture", 8):
        try save(try await capture(args[1], args[2], Array(args.dropFirst(4))), args[3])
    case ("pair", 4):
        try save(try pair(still(args[1]), still(args[2])), args[3])
    default: throw fail(usage)
    }
} catch {
    FileHandle.standardError.write(Data("Review comparison failed: \(error)\n".utf8))
    exit(1)
}
