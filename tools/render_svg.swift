// Zeichnet ein SVG als PNG mit 512 x 512 Pixeln (durchsichtiger Grund). Aufruf: render_svg <datei.svg> <ziel.png>
import AppKit

let arguments = CommandLine.arguments
guard arguments.count == 3, let image = NSImage(contentsOfFile: arguments[1]), image.size.width > 0, image.size.height > 0,
      let bitmap = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: 512, pixelsHigh: 512, bitsPerSample: 8,
                                    samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB,
                                    bytesPerRow: 0, bitsPerPixel: 0)
else { exit(1) }
let scale = 512 / max(image.size.width, image.size.height)
let size = NSSize(width: image.size.width * scale, height: image.size.height * scale)
NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: bitmap)
NSGraphicsContext.current?.imageInterpolation = .high
image.draw(in: NSRect(x: (512 - size.width) / 2, y: (512 - size.height) / 2, width: size.width, height: size.height))
NSGraphicsContext.current?.flushGraphics()
guard let data = bitmap.representation(using: .png, properties: [:]) else { exit(1) }
do { try data.write(to: URL(fileURLWithPath: arguments[2])) } catch { exit(1) }
