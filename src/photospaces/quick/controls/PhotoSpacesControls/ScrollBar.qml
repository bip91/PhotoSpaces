// Thin, wider under the mouse; never too small to be taken hold of.
import QtQuick
import QtQuick.Templates as T

T.ScrollBar {
    id: bar
    implicitWidth: vertical ? 12 : implicitContentWidth
    implicitHeight: vertical ? implicitContentHeight : 12
    padding: 2
    visible: policy !== T.ScrollBar.AlwaysOff
    minimumSize: Math.min(1, 44 / Math.max(1, vertical ? height : width))
    contentItem: Item {
        opacity: bar.policy === T.ScrollBar.AlwaysOn || bar.size < 1 ? 1 : 0
        Rectangle {
            property int thick: bar.pressed || bar.hovered ? 8 : 5
            anchors.right: bar.vertical ? parent.right : undefined
            anchors.bottom: bar.vertical ? undefined : parent.bottom
            width: bar.vertical ? thick : parent.width
            height: bar.vertical ? parent.height : thick
            radius: thick / 2
            color: bar.pressed ? colours.muted : bar.hovered ? colours.handle_over : colours.border_strong
            Behavior on thick { NumberAnimation { duration: 120 } }
        }
    }
}
