// The few one chooses among: the dividers of a box, side by side.
import QtQuick

Item {
    Rectangle { x: 2; y: 4; width: parent.width; height: parent.height - 4; radius: 7; color: colours.shadow }
    Rectangle {
        y: 2; width: parent.width; height: parent.height - 2
        topLeftRadius: 8; topRightRadius: 8
        color: "#EAE5D0"
        border.color: colours.border_strong
    }
}
