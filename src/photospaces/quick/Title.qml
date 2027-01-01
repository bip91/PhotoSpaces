// What tells, not what acts: a day, a page, a window. In the theme's letters for it.
import QtQuick

Txt {
    property int more: theme.titleMore  // Above the text's size.
    tells: true
    font.pixelSize: page.display.fontSize + more
    font.weight: theme.titleBold ? Font.Bold : Font.Normal
    font.italic: theme.titleItalic
}
