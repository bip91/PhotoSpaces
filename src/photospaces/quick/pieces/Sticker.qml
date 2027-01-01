// « Peut-être : … »: a school label, its red line, not stuck yet.
import QtQuick
import QtQuick.Effects

Item {
    RectangularShadow { anchors.fill: label; offset.y: 1; blur: 5; radius: 5; color: colours.shadow }
    Rectangle {
        id: label
        anchors.fill: parent
        radius: 5
        color: colours.slip
        border.color: colours.border
        Rectangle { anchors.fill: parent; anchors.margins: 3; radius: 3; color: "transparent"; border.color: colours.accent; opacity: 0.7 }
    }
}
