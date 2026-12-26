// A button with a word: plain, primary (blue), danger (the trash's brick) or quiet.
import QtQuick
import QtQuick.Controls

AbstractButton {
    id: b
    property bool primary: false
    property bool danger: false
    property bool quiet: false
    property bool small: false
    property string tip: ""
    property string glyph: ""  // An icon before the word (quick/icons.py), if any.
    implicitHeight: small ? Math.max(30, word.implicitHeight + 10) : Math.max(34, word.implicitHeight + 14)
    implicitWidth: content.implicitWidth + (small ? 20 : 28)
    hoverEnabled: true
    focusPolicy: Qt.TabFocus  // A click leaves the keyboard where it was (the grid).
    opacity: enabled ? 1 : 0.45
    ToolTip.visible: tip !== "" && hovered
    ToolTip.text: tip
    ToolTip.delay: 600

    background: Rectangle {
        radius: 8
        color: b.primary ? (b.down ? colours.accent_dark : colours.accent)
                         : (b.down ? colours.accent_light : (b.quiet && !b.hovered ? "transparent" : colours.panel))
        border.width: b.primary ? 0 : 1
        border.color: b.danger ? colours.trash
                      : (b.hovered ? colours.accent : (b.quiet ? colours.border : colours.border_strong))
        Behavior on border.color { ColorAnimation { duration: 120 } }
    }
    contentItem: Item {
        implicitWidth: content.implicitWidth
        implicitHeight: content.implicitHeight
        Row {
            id: content
            anchors.centerIn: parent
            spacing: 6
            Image {
                visible: b.glyph !== ""
                anchors.verticalCenter: parent.verticalCenter
                source: b.glyph !== "" ? "image://icon/" + b.glyph + "/" + word.color : ""
                sourceSize: Qt.size(36, 36)
                width: 18; height: 18
            }
            Txt {
                id: word
                anchors.verticalCenter: parent.verticalCenter
                text: b.text
                font.pixelSize: page.display.fontSize - (b.small ? 3 : 2)
                font.weight: b.primary || b.danger ? Font.DemiBold : Font.Medium
                color: b.primary ? "white" : (b.danger ? colours.trash_dark : (b.quiet ? colours.muted : colours.text))
            }
        }
    }
}
