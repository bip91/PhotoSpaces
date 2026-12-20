// « Visages à nommer » (quick/faces.py): the dark card of the big view, one
// group of faces at a time. A click on a face puts it aside; a name, then
// « Nommer »; « Plus tard » goes on. Python decides, this only draws.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: card
    color: "#5E5C57"  // The page behind, dimmed.
    visible: page.faces.shown
    focus: visible

    readonly property color line: "#2E2D2A"
    readonly property int faceSide: Math.max(112, page.display.fontSize * 7)

    Keys.onPressed: (event) => {
        if (event.key === Qt.Key_Escape) { page.faces.close(); event.accepted = true }
    }
    onVisibleChanged: if (visible) nameField.forceActiveFocus()
    Connections {  // Another group: its proposed name, ready to be accepted.
        target: page.faces
        function onChanged() { nameField.text = page.faces.suggestion; if (card.visible) nameField.forceActiveFocus() }
    }

    Rectangle {
        anchors.fill: parent
        anchors.margins: 24
        radius: 12
        color: colours.dark_bg
        clip: true

        ColumnLayout {
            anchors.fill: parent
            spacing: 0

            // -- the band across the top: where we are, close ---------------------
            Item {
                Layout.fillWidth: true
                Layout.preferredHeight: 60
                Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: card.line }
                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 20; anchors.rightMargin: 20
                    spacing: 20
                    Txt { text: "Visages à nommer"; color: colours.dark_text
                          font.pixelSize: page.display.fontSize; font.weight: Font.Bold }
                    Txt { text: page.faces.where; color: colours.dark_muted; Layout.fillWidth: true }
                    CardButton { text: "Fermer"; tip: "Revenir aux photos (Échap)"; onClicked: page.faces.close() }
                }
            }

            // -- the question and the faces ----------------------------------------
            ColumnLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.margins: 28
                spacing: 18
                visible: !page.faces.finished
                Txt {
                    text: page.faces.question
                    color: colours.dark_text
                    font.pixelSize: page.display.fontSize + 2
                    font.weight: Font.DemiBold
                }
                Txt {
                    text: page.faces.hint
                    color: colours.dark_muted
                    visible: text !== ""
                    Layout.fillWidth: true
                    wrapMode: Text.WordWrap
                }
                GridView {
                    id: faceGrid
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    cellWidth: card.faceSide + 16
                    cellHeight: card.faceSide + 16
                    model: page.faces.faces
                    boundsBehavior: Flickable.StopAtBounds
                    ScrollBar.vertical: ScrollBar {}
                    delegate: Item {
                        required property var modelData
                        required property int index
                        width: faceGrid.cellWidth; height: faceGrid.cellHeight
                        Rectangle {
                            id: frame
                            anchors.centerIn: parent
                            width: card.faceSide; height: card.faceSide
                            radius: 10
                            color: "#2A2A27"
                            border.width: hover.containsMouse ? 2 : 0
                            border.color: page.faces.alone ? colours.accent : colours.trash
                            Image {
                                anchors.fill: parent
                                anchors.margins: 2
                                asynchronous: true
                                fillMode: Image.PreserveAspectCrop
                                sourceSize: Qt.size(card.faceSide * 2, card.faceSide * 2)
                                source: modelData.src
                            }
                            Rectangle {  // The rounded corners: a frame of the card's colour.
                                anchors.fill: parent
                                color: "transparent"
                                radius: 12
                                border.width: 3
                                border.color: colours.dark_bg
                            }
                            Rectangle {  // What a click will do, said on the face.
                                visible: hover.containsMouse
                                anchors.bottom: parent.bottom; anchors.left: parent.left; anchors.right: parent.right
                                anchors.margins: 3
                                height: aside.implicitHeight + 10
                                color: "#CC1E1D1B"
                                Txt {
                                    id: aside
                                    anchors.centerIn: parent
                                    text: page.faces.alone ? "Le nommer" : "Pas cette personne"
                                    color: colours.dark_text
                                    font.pixelSize: page.display.fontSize - 3
                                }
                            }
                            MouseArea {
                                id: hover
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: page.faces.clickFace(index)
                                ToolTip.visible: containsMouse
                                ToolTip.text: modelData.tip
                                ToolTip.delay: 800
                            }
                        }
                    }
                }
            }

            // -- every group seen ----------------------------------------------------
            Item {
                Layout.fillWidth: true
                Layout.fillHeight: true
                visible: page.faces.finished
                ColumnLayout {
                    anchors.centerIn: parent
                    spacing: 18
                    Txt {
                        Layout.alignment: Qt.AlignHCenter
                        horizontalAlignment: Text.AlignHCenter
                        text: "C'est tout pour cette fois."
                        color: colours.dark_text
                        font.pixelSize: page.display.fontSize + 2
                    }
                    Txt {
                        Layout.alignment: Qt.AlignHCenter
                        horizontalAlignment: Text.AlignHCenter
                        text: "Les personnes nommées sont à gauche, sous « Personnes »."
                        color: colours.dark_muted
                    }
                    RowLayout {
                        Layout.alignment: Qt.AlignHCenter
                        spacing: 12
                        CardButton { text: "‹ Revenir aux groupes laissés"; visible: page.faces.canGoBack
                                     onClicked: page.faces.previous() }
                        CardButton { text: "Fermer"; fill: colours.accent; edgeColour: "transparent"
                                     onClicked: page.faces.close() }
                    }
                }
            }

            // -- the name: typed, or one already given ------------------------------
            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: naming.implicitHeight + 32
                visible: !page.faces.finished
                color: "transparent"
                Rectangle { anchors.top: parent.top; width: parent.width; height: 1; color: card.line }
                ColumnLayout {
                    id: naming
                    anchors.fill: parent
                    anchors.margins: 16
                    anchors.leftMargin: 28; anchors.rightMargin: 28
                    spacing: 12
                    Flow {  // The names already given, filtered by what is typed: a click names.
                        Layout.fillWidth: true
                        spacing: 8
                        visible: page.faces.people.length > 0 && !page.faces.alone
                        Txt { text: "C'est :"; color: colours.dark_muted; height: 36; verticalAlignment: Text.AlignVCenter }
                        Repeater {
                            model: page.faces.people
                            CardButton {
                                required property string modelData
                                text: modelData
                                fill: modelData === page.faces.suggestion ? "#2E4A7A" : "transparent"
                                onClicked: page.faces.name(modelData)
                            }
                        }
                        Txt { text: page.faces.morePeople; visible: text !== ""; color: colours.dark_muted
                              height: 36; verticalAlignment: Text.AlignVCenter }
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 12
                        CardButton { text: "‹"; tip: "Le groupe d'avant"; enabled: page.faces.canGoBack
                                     onClicked: page.faces.previous() }
                        Txt { text: "Nom :"; color: colours.dark_text; visible: !page.faces.alone }
                        TextField {
                            id: nameField
                            objectName: "nameField"
                            visible: !page.faces.alone
                            Layout.preferredWidth: 340
                            font.family: "Inter"; font.pixelSize: page.display.fontSize - 1
                            color: colours.dark_text
                            placeholderText: "Prénom ou surnom"
                            placeholderTextColor: colours.dark_muted
                            selectByMouse: true
                            leftPadding: 10
                            background: Rectangle {
                                implicitHeight: 40
                                radius: 8; color: "#2A2A27"
                                border.width: nameField.activeFocus ? 2 : 1
                                border.color: nameField.activeFocus ? colours.accent : colours.dark_border
                            }
                            onTextChanged: page.faces.typed(text)
                            onAccepted: page.faces.accept()
                        }
                        CardButton {
                            text: page.faces.nameButton
                            visible: !page.faces.alone
                            fill: colours.accent; edgeColour: "transparent"
                            enabled: nameField.text.trim() !== ""
                            tip: "Ces visages sont cette personne"
                            onClicked: page.faces.name(nameField.text)
                        }
                        Item { Layout.fillWidth: true }
                        CardButton {
                            text: page.faces.unidentifyText
                            tip: "Personne à nommer (un inconnu, au second plan) : "
                                 + "on ne vous montrera plus ces visages. « Annuler » les fait revenir."
                            onClicked: page.faces.unidentify()
                        }
                        CardButton {
                            text: "Plus tard ›"
                            tip: "Passer au groupe suivant sans nommer"
                            onClicked: page.faces.later()
                        }
                    }
                }
            }
        }
    }
}
