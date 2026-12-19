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
        ListView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            model: page.column
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar {}
            delegate: ViewLine { width: ListView.view.width; data_: modelData }
        }
        Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: colours.border }
        Item { Layout.preferredHeight: 4 }
        Repeater {
            model: page.columnEnd
            delegate: ViewLine { Layout.fillWidth: true; data_: modelData }
        }
        Item { Layout.preferredHeight: 8 }
        // The chosen line's own verbs, visible (no right click needed).
        Btn {
            Layout.fillWidth: true
            Layout.bottomMargin: 6
            visible: page.folderChosen
            small: true
            text: "Retirer ce dossier de la liste"
            tip: "Le dossier et ses photos restent sur le disque, intacts."
            onClicked: page.closeChosenFolder()
        }
        RowLayout {
            Layout.fillWidth: true
            Layout.bottomMargin: 6
            visible: page.collectionChosen
            spacing: 6
            Btn { Layout.fillWidth: true; small: true; text: "Renommer…"; onClicked: page.renameChosen() }
            Btn {
                Layout.fillWidth: true; small: true; text: "Supprimer"
                tip: "Supprime la collection seulement : ses photos restent en place."
                onClicked: page.deleteChosen()
            }
        }
        Btn {
            Layout.fillWidth: true
            text: "Ouvrir un dossier…"
            onClicked: page.askFolder()
        }
    }
}
