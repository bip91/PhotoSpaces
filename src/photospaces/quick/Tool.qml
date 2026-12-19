// An action of the bottom bar: its icon, and its word under it (never an icon alone).
import QtQuick
import QtQuick.Controls

AbstractButton {
    id: t
    property string glyph
    property color tint: colours.text
    property string tip: ""
    implicitWidth: Math.max(72, word.implicitWidth + 16)
    implicitHeight: 26 + 3 + word.implicitHeight + 10
    hoverEnabled: true
    focusPolicy: Qt.TabFocus
    opacity: enabled ? 1 : 0.4
    ToolTip.visible: tip !== "" && hovered
    ToolTip.text: tip
    ToolTip.delay: 600
    background: Rectangle {
        radius: 8
        color: t.down ? colours.accent_light : (t.hovered ? colours.panel : "transparent")
        border.color: t.hovered ? colours.border_strong : "transparent"
    }
    contentItem: Column {
        spacing: 3
        Image {
            anchors.horizontalCenter: parent.horizontalCenter
            source: "image://icon/" + t.glyph + "/" + t.tint
            sourceSize: Qt.size(26, 26)
            width: 26; height: 26
        }
        Txt {
            id: word
            anchors.horizontalCenter: parent.horizontalCenter
            text: t.text
            font.pixelSize: page.display.fontSize - 2
            font.weight: Font.Medium
            color: t.tint
        }
    }
}
