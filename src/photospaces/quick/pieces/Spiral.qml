// What holds the sheet: the wire of a spiral, through the holes of both pages.
import QtQuick

Item {
    Image {
        x: -7; width: 26; height: parent.height
        source: theme.pieces + "spiral.png"
        fillMode: Image.TileVertically
        verticalAlignment: Image.AlignTop
    }
}
