// Text in the page's font; sizes follow A−/A+ (page.display.fontSize).
import QtQuick

Text {
    font.family: "Inter"
    font.pixelSize: page.display.fontSize - 1
    color: colours.text
    verticalAlignment: Text.AlignVCenter
    elide: Text.ElideRight
    textFormat: Text.PlainText
}
