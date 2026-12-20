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
        // The tab « Étiquettes »: which kind of tag (people now; objects, all the tags later).
        Flow {
            Layout.fillWidth: true
            Layout.bottomMargin: 10
            visible: page.currentTab === "tags"
            spacing: 6
            Repeater {
                model: [{"label": "Personnes", "ready": true, "tip": "Les visages trouvés et les personnes nommées"},
                        {"label": "Objets", "ready": false, "tip": "Bientôt : bateau, voiture… reconnus sur les photos"},
                        {"label": "Toutes", "ready": false, "tip": "Bientôt : toutes les étiquettes déjà posées"}]
                Btn {
                    required property var modelData
                    small: true
                    primary: modelData.ready
                    enabled: modelData.ready
                    text: modelData.label
                    tip: modelData.tip
                }
            }
        }
        ListView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            model: page.column.lines
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar {}
            delegate: ViewLine { width: ListView.view.width; data_: modelData }
        }
        Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: colours.border }
        Item { Layout.preferredHeight: 4 }
        Repeater {
            model: page.column.end
            delegate: ViewLine { Layout.fillWidth: true; data_: modelData }
        }
        Item { Layout.preferredHeight: 8 }
        // The chosen line's own verbs, visible (no right click needed).
        Btn {
            Layout.fillWidth: true
            Layout.bottomMargin: 6
            visible: page.column.folderChosen
            small: true
            text: "Retirer de la liste"
            tip: "Retirer ce dossier de la liste : le dossier et ses photos restent sur le disque, intacts."
            onClicked: page.column.closeChosenFolder()
        }
        RowLayout {
            Layout.fillWidth: true
            Layout.bottomMargin: 6
            visible: page.column.collectionChosen
            spacing: 6
            Repeater {  // Its views kept: « Diaporama », « Livre ».
                model: page.column.views
                Btn {
                    required property var modelData
                    Layout.fillWidth: true; small: true; text: modelData.label
                    tip: "Montrer cette collection comme elle a été gardée"
                    onClicked: page.column.showChosen(modelData.key)
                }
            }
            Btn {
                Layout.fillWidth: true; small: true; text: "Voir ses photos"
                visible: page.column.personChosen
                tip: "Ses photos dans l'onglet « Photos », par le filtre « Personne »"
                onClicked: page.column.showPersonPhotos()
            }
            Btn { Layout.fillWidth: true; small: true; text: "Renommer…"; onClicked: page.column.renameChosen() }
            Btn {
                Layout.fillWidth: true; small: true; text: "Supprimer"
                visible: page.column.canDelete
                tip: "Supprime la collection seulement : ses photos restent en place."
                onClicked: page.column.deleteChosen()
            }
        }
        Btn {
            Layout.fillWidth: true
            visible: page.currentTab === "photos"
            text: "Ouvrir un dossier…"
            onClicked: page.askFolder()
        }
    }
}
