// What holds the photo: a piece of tape, across its top edge.
import QtQuick

Item {
    Image {
        anchors.horizontalCenter: parent.horizontalCenter
        y: -9
        rotation: Math.round(parent.width) % 7 - 3  // Each its own way, the same at each look.
        source: theme.pieces + "tape.png"
    }
}
