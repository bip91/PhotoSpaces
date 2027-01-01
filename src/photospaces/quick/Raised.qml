// What is over the page (a menu, a window, a card): white, a soft shadow under it. Its thin edge
// stays, for a screen or a computer that draws no shadow.
import QtQuick
import QtQuick.Effects

Item {
    property alias radius: face.radius
    property alias color: face.color
    property alias border: face.border
    default property alias content: face.data
    RectangularShadow {
        anchors.fill: face
        radius: face.radius
        offset.y: 6
        blur: 24
        color: colours.shadow
    }
    Rectangle {
        id: face
        anchors.fill: parent
        color: colours.panel
        radius: 10 * theme.round
        border.color: colours.border
    }
}
