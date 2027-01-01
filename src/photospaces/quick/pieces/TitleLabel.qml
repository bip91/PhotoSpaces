// The one chosen: the leather label of a book's spine, its title in gold between two gold lines.
import QtQuick

Rectangle {
    color: colours.binding
    Image { anchors.fill: parent; source: theme.bindingMatter; fillMode: Image.Tile; opacity: 0.7 }
    Rectangle { x: 2; width: parent.width - 4; y: 2; height: 1; color: colours.gilt }
    Rectangle { x: 2; width: parent.width - 4; y: parent.height - 3; height: 1; color: colours.gilt }
    Rectangle { x: 2; width: parent.width - 4; y: 4; height: 1; color: colours.gilt; opacity: 0.45 }
    Rectangle { x: 2; width: parent.width - 4; y: parent.height - 5; height: 1; color: colours.gilt; opacity: 0.45 }
}
