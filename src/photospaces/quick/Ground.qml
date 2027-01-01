// What the page lies on (presentation/themes): a colour, its matter, the light from above.
import QtQuick

Rectangle {
    property bool framing: true  // Around the page; else the page itself, under the photos.
    color: framing ? colours.frame : colours.background
    Image {
        anchors.fill: parent
        source: parent.framing ? theme.frameMatter : theme.pageMatter
        fillMode: Image.Tile
        horizontalAlignment: Image.AlignLeft; verticalAlignment: Image.AlignTop
    }
    Rectangle {  // Not under round photos: their corners are drawn in the plain colour.
        visible: parent.framing || !theme.photoRound
        width: parent.width; height: Math.min(parent.height, 420)
        gradient: Gradient {
            GradientStop { position: 0; color: colours.light }
            GradientStop { position: 1; color: "#00FFFFFF" }
        }
    }
    Loader {  // What the page has at its corners.
        anchors.fill: parent
        active: !parent.framing && theme.pageCorners !== ""
        source: active ? "pieces/" + theme.pageCorners + ".qml" : ""
    }
    Rectangle {  // The fold of the page, on the side of the binding.
        visible: !parent.framing && theme.fold
        width: 46; height: parent.height
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: "#30593A16" }
            GradientStop { position: 0.35; color: "#12593A16" }
            GradientStop { position: 1; color: "#00593A16" }
        }
    }
    Rectangle {  // The spine: cloth, leather.
        visible: parent.framing && theme.bound
        width: 10; height: parent.height
        color: colours.binding
        Image { anchors.fill: parent; source: theme.bindingMatter; fillMode: Image.Tile
                horizontalAlignment: Image.AlignLeft; verticalAlignment: Image.AlignTop }
        Rectangle {
            anchors.fill: parent
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: "#66000000" }
                GradientStop { position: 0.45; color: "#1AFFFFFF" }
                GradientStop { position: 1; color: "#40000000" }
            }
        }
        Rectangle { x: 6; width: 1; height: parent.height; color: colours.gilt }
    }
}
