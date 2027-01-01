// Around a checked photo: orange tape at its corners, as one marks a place on the floor.
import QtQuick

Item {
    id: marks
    Repeater {
        model: 4
        Item {
            readonly property bool far: index % 2 === 1
            readonly property bool low: index > 1
            x: far ? marks.width - width : 0; y: low ? marks.height - height : 0
            width: Math.min(40, marks.width / 3); height: Math.min(40, marks.height / 3)
            Rectangle { color: "white"; width: parent.width; height: 10; y: parent.low ? parent.height - 10 : 0 }
            Rectangle { color: "white"; width: 10; height: parent.height; x: parent.far ? parent.width - 10 : 0 }
            Rectangle { color: colours.gilt; width: parent.width - 1.5; height: 8.5; x: parent.far ? 1.5 : 0; y: parent.low ? parent.height - 8.5 : 0 }
            Rectangle { color: colours.gilt; width: 8.5; height: parent.height - 1.5; x: parent.far ? parent.width - 8.5 : 0; y: parent.low ? 1.5 : 0 }
        }
    }
}
