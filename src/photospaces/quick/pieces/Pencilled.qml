// « Peut-être : … »: a word in pencil, underlined with a light hand.
import QtQuick

Item {
    Image {
        anchors.bottom: parent.bottom
        width: parent.width; height: 6
        source: theme.pieces + "pencil.png"
        fillMode: Image.TileHorizontally
    }
}
