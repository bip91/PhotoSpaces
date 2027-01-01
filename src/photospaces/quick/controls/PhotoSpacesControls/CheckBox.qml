import QtQuick
import QtQuick.Templates as T

T.CheckBox {
    id: box
    implicitWidth: implicitContentWidth + leftPadding + rightPadding
    implicitHeight: Math.max(implicitContentHeight, 22) + topPadding + bottomPadding
    padding: 6; leftPadding: 0
    spacing: 10
    hoverEnabled: true
    indicator: Rectangle {
        x: box.leftPadding
        y: (box.height - height) / 2
        width: 20; height: 20; radius: 5 * theme.round
        color: box.checked ? colours.accent : colours.panel
        border.width: box.checked ? 0 : 1.5
        border.color: box.hovered || box.visualFocus ? colours.accent : colours.handle_over
        Image {
            anchors.centerIn: parent
            visible: box.checked
            width: 16; height: 16
            sourceSize: Qt.size(16, 16)
            source: "image://icon/check/#FFFFFF"
        }
    }
    contentItem: Text {
        leftPadding: box.indicator.width + box.spacing
        text: box.text
        font: box.font
        color: colours.text
        opacity: box.enabled ? 1 : 0.6
        verticalAlignment: Text.AlignVCenter
        wrapMode: Text.Wrap
    }
}
