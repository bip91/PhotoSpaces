// The film the photo is on: its holes, its edge running on to the next one.
import QtQuick

Item {
    Rectangle {
        x: -7; width: parent.width + 14; height: parent.height
        color: colours.print
    }
    component Holes: Image {
        x: -7; width: parent.width + 14; height: 15
        source: theme.pieces + "holes.png"
        fillMode: Image.TileHorizontally; horizontalAlignment: Image.AlignLeft
    }
    Holes { }
    Holes { y: parent.height - 15 }
}
