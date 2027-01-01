// What holds the sheet: a strip of leather over the fold, sewn to the page and to the sheet.
import QtQuick

Rectangle {
    color: colours.binding
    Image { anchors.fill: parent; source: theme.bindingMatter; fillMode: Image.Tile }
    Rectangle {  // Hollow along the fold.
        anchors.fill: parent
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: "#1AFFFFFF" }
            GradientStop { position: 0.5; color: "#73000000" }
            GradientStop { position: 1; color: "#1AFFFFFF" }
        }
    }
    component Seam: Column {  // A thread in, out, in.
        y: 5
        height: parent.height - 10
        spacing: 7
        clip: true
        Repeater {
            model: Math.ceil(parent.parent.height / 16)
            Rectangle { width: 1.5; height: 9; radius: 1; color: colours.gilt }
        }
    }
    Seam { x: 2.5 }
    Seam { x: parent.width - 4 }
}
