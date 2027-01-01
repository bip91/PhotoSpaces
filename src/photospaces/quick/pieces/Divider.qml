// The one chosen: the tab of a divider, in front of the others.
import QtQuick

Item {
    Rectangle { x: 1; y: 2; width: parent.width; height: parent.height; radius: 6; color: colours.shadow }
    Rectangle {
        anchors.fill: parent
        topLeftRadius: 7; topRightRadius: 7
        color: "#F2DEA6"
        border.color: "#C9AC66"
        Rectangle { y: parent.height - 4; x: 6; width: parent.width - 12; height: 1; color: "#B3453A"; opacity: 0.7 }
    }
}
