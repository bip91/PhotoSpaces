// « Peut-être : … »: a strip of white tape, held by orange ones, to be written on.
import QtQuick
import QtQuick.Effects

Item {
    RectangularShadow { anchors.fill: strip; offset.y: 1; blur: 5; color: colours.shadow }
    Rectangle {
        id: strip
        anchors.fill: parent
        color: colours.slip
        border.color: colours.border
        Rectangle { width: 6; height: parent.height; color: colours.gilt }
    }
}
