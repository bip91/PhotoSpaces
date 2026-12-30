// The column of views: each a source of photos; the trash at the bottom.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    color: colours.sidebar
    Rectangle { anchors.right: parent.right; width: 1; height: parent.height; color: colours.border }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 12
        anchors.rightMargin: 13
        spacing: 0
        // The tab « Étiquettes »: which kind of tag, from a list (there may be many).
        Btn {
            id: kindButton
            Layout.fillWidth: true
            Layout.bottomMargin: 10
            visible: page.currentTab === "tags"
            text: "Type : " + page.column.tagKind + " ▾"
            tip: "Le type d'étiquettes montré : personnes, objets…"
            onClicked: kindMenu.show(page.column.tagKindMenu(), kindButton, false)
            MenuPopup { id: kindMenu; menuWidth: 260 }
            MenuPopup { id: lineMenu; menuWidth: 300 }  // A line's « … » (a place's own verbs).
        }
        ListView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            model: page.column.lines
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar {}
            delegate: ViewLine {
                width: ListView.view.width; data_: modelData
                onMenu: (which, anchor) => lineMenu.show(page.column.lineMenu(which), anchor, false)
            }
        }
        Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: colours.border }
        Item { Layout.preferredHeight: 4 }
        Repeater {
            model: page.column.end
            delegate: ViewLine { Layout.fillWidth: true; data_: modelData }
        }
        Item { Layout.preferredHeight: 8 }
    }
}
