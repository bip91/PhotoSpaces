// « Peut-être : … »: a slip of paper laid in the book, held by its left end; not yet part of it.
import QtQuick
import QtQuick.Effects

Item {
    RectangularShadow { anchors.fill: slip; offset.x: 1; offset.y: 2; blur: 7; color: colours.shadow }
    Rectangle {
        id: slip
        anchors.fill: parent
        color: colours.slip
        Image { anchors.fill: parent; source: theme.pageMatter; fillMode: Image.Tile }
        Rectangle { width: 5; height: parent.height; color: colours.accent; opacity: 0.75 }
    }
}
