// The list under the search field (or above the action line) while typing.
// Not a popup: the typing field keeps the keyboard, ↑ ↓ move here.
import QtQuick
import QtQuick.Controls

Rectangle {
    id: box
    property alias currentIndex: list.currentIndex
    readonly property int count: list.count
    signal chosen(int index)

    function move(step) {
        if (list.count) list.currentIndex = (list.currentIndex + step + list.count) % list.count
    }

    color: colours.panel
    radius: 10
    border.color: colours.border_strong
    height: Math.min(list.contentHeight, 9 * 40) + 10
    visible: list.count > 0

    ListView {
        id: list
        anchors.fill: parent
        anchors.margins: 5
        clip: true
        model: page.suggestions.lines
        currentIndex: 0
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar {}
        onModelChanged: currentIndex = 0
        delegate: Rectangle {
            width: ListView.view.width
            height: 40
            radius: 6
            color: ListView.isCurrentItem ? colours.accent_light : "transparent"
            Row {
                anchors.left: parent.left; anchors.leftMargin: 14
                anchors.right: count.left; anchors.rightMargin: 12
                anchors.verticalCenter: parent.verticalCenter
                spacing: 12
                Txt {
                    id: label
                    text: modelData.text
                    width: Math.min(implicitWidth, parent.width)
                    font.weight: modelData.bold ? Font.Bold : (modelData.enabled ? Font.Medium : Font.Normal)
                    color: modelData.colour
                }
                Txt {
                    text: modelData.detail
                    width: Math.max(0, parent.width - label.width - 12)
                    visible: text !== "" && width > 30
                    color: colours.muted
                    font.pixelSize: page.display.fontSize - 2
                }
            }
            Txt {
                id: count
                anchors.right: parent.right; anchors.rightMargin: 14
                anchors.verticalCenter: parent.verticalCenter
                text: modelData.count
                color: colours.muted
                font.pixelSize: page.display.fontSize - 2
            }
            MouseArea {
                anchors.fill: parent
                hoverEnabled: true
                onEntered: list.currentIndex = index
                onClicked: box.chosen(index)
            }
        }
    }
}
