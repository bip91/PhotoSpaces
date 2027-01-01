// Text in the page's font; sizes follow A−/A+ (page.display.fontSize).
import QtQuick

Text {
    property bool tells: false  // A day, a place, a name: the theme's letters for what is told (Title.qml).
    font.family: tells ? theme.tells : theme.acts
    font.features: theme.oldFigures ? { "onum": 1 } : {}
    font.pixelSize: page.display.fontSize - 1
    color: colours.text
    verticalAlignment: Text.AlignVCenter
    elide: Text.ElideRight
    textFormat: Text.PlainText
}
