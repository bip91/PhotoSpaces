// « Photos » and « Étiquettes » (decided 2026-12-20, maquette Personnes):
// two pages of the same make; the tab chosen is underlined.
import QtQuick
import QtQuick.Layouts

RowLayout {
    spacing: 4
    Repeater {
        model: [{"key": "photos", "label": "Photos"}, {"key": "tags", "label": "Étiquettes"}]
        Rectangle {
            required property var modelData
            readonly property bool chosen: page.currentTab === modelData.key
            implicitWidth: word.implicitWidth + 24
            implicitHeight: 40
            radius: 8
            color: area.containsMouse && !chosen ? "#F0EEE9" : "transparent"
            Txt {
                id: word
                anchors.centerIn: parent
                text: modelData.label
                font.pixelSize: page.display.fontSize + 1
                font.weight: parent.chosen ? Font.Bold : Font.Normal
                color: parent.chosen ? colours.text : colours.muted
            }
            Rectangle {
                visible: parent.chosen
                anchors.bottom: parent.bottom; anchors.horizontalCenter: parent.horizontalCenter
                width: word.implicitWidth; height: 3; radius: 1.5
                color: colours.accent
            }
            MouseArea {
                id: area
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: page.setTab(parent.modelData.key)
            }
            Accessible.role: Accessible.PageTab
            Accessible.name: modelData.label
        }
    }
}
