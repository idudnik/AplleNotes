import AppKit
import Foundation

guard CommandLine.arguments.count == 4,
      let fontSize = Double(CommandLine.arguments[2]),
      let titleFontSize = Double(CommandLine.arguments[3]) else { exit(2) }
let contents = try String(contentsOfFile: CommandLine.arguments[1], encoding: .utf8)
let attributed = try NSAttributedString(
    data: Data(contents.utf8),
    options: [
        .documentType: NSAttributedString.DocumentType.html,
        .characterEncoding: String.Encoding.utf8.rawValue,
    ],
    documentAttributes: nil
)
let richText = NSMutableAttributedString(attributedString: attributed)
let fullRange = NSRange(location: 0, length: richText.length)
richText.enumerateAttribute(.font, in: fullRange) { value, range, _ in
    let original = (value as? NSFont) ?? NSFont.systemFont(ofSize: fontSize)
    let resized = NSFontManager.shared.convert(original, toSize: fontSize)
    richText.addAttribute(.font, value: resized, range: range)
}
if let firstBreak = richText.string.firstIndex(of: "\n") {
    let titleLength = richText.string.distance(from: richText.string.startIndex, to: firstBreak)
    let titleRange = NSRange(location: 0, length: titleLength)
    richText.enumerateAttribute(.font, in: titleRange) { value, range, _ in
        let original = (value as? NSFont) ?? NSFont.boldSystemFont(ofSize: titleFontSize)
        let resized = NSFontManager.shared.convert(original, toSize: titleFontSize)
        richText.addAttribute(.font, value: resized, range: range)
    }
}
let pasteboard = NSPasteboard.general
pasteboard.clearContents()
guard pasteboard.writeObjects([richText]) else { exit(1) }
pasteboard.setString(contents, forType: .html)
