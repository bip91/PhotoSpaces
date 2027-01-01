// « Peut-être : … »: a note folded in three, not opened yet.
import QtQuick
import QtQuick.Effects

Item {
    RectangularShadow { anchors.fill: note; offset.y: 2; blur: 6; color: colours.shadow }
    Rectangle {
        id: note
        anchors.fill: parent
        color: colours.slip
        component Crease: Rectangle {
            width: 14; height: parent.height
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: "#00000000" }
                GradientStop { position: 0.49; color: "#14000000" }
                GradientStop { position: 0.5; color: "#00000000" }
            }
        }
        Crease { x: parent.width * 0.34 }
        Crease { x: parent.width * 0.68 }
    }
}
