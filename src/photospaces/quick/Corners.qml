// Rounds what it is laid over, as the last child of a clipped item: the frame's colour outside the
// corners (no mask: nothing more to draw while scrolling), as lit as the frame is there.
import QtQuick

Item {
    id: corners
    readonly property int size: 12
    anchors.fill: parent
    z: 50
    component Ring: Rectangle {
        x: -corners.size; y: -corners.size
        width: corners.width + 2 * corners.size; height: corners.height + 2 * corners.size
        radius: corners.size * (1 + theme.round)
        color: "transparent"
        border.width: corners.size
    }
    Ring { border.color: colours.frame }
    Item {  // The light from above (Ground.qml), under the band: 64 px down its 420.
        width: parent.width; height: corners.size
        clip: true
        Ring { border.color: Qt.alpha(colours.light, Qt.color(colours.light).a * 0.84) }
    }
}
