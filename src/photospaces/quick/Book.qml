// « Livre » (docs/05 A15, step V4b): the album laid out in pages, two side
// by side, on the dark card of the big view. Python (quick/book.py) says
// which pages, which frames, what each one says; this only draws paper,
// photos and words, and passes clicks and keys on.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: bookView
    color: "#5E5C57"  // The page behind, dimmed.
    visible: page.book.shown
    focus: visible

    readonly property color line: "#2E2D2A"
    readonly property color edge: "#4A4944"
    readonly property color paper: "#FBFAF7"
    readonly property color ink: "#1F1E1C"
    // A page's proportions (width / height): A4 standing.
    readonly property real ratio: 1 / 1.414

    Keys.onPressed: (event) => {
        const b = page.book
        if (event.key === Qt.Key_Left) b.previous()
        else if (event.key === Qt.Key_Right) b.next()
        else if (event.key === Qt.Key_Escape) b.close()
        else return
        event.accepted = true
    }
    MouseArea { anchors.fill: parent; onPressed: (m) => { bookView.forceActiveFocus(); m.accepted = false } }

    Rectangle {  // The card.
        anchors.fill: parent
        anchors.margins: 24
        radius: 12
        color: colours.dark_bg
        clip: true

        ColumnLayout {
            anchors.fill: parent
            spacing: 0

            // -- the band across the top -----------------------------------------
            Item {
                Layout.fillWidth: true
                Layout.preferredHeight: 60
                Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: bookView.line }
                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 20; anchors.rightMargin: 20
                    spacing: 20
                    Txt { text: "Livre · " + page.book.title; color: colours.dark_text
                          font.pixelSize: page.display.fontSize; font.weight: Font.Bold }
                    Txt { text: page.book.where; color: colours.dark_muted; Layout.fillWidth: true
                          elide: Text.ElideRight }
                    Row {
                        spacing: 8
                        Txt { text: "Photos par page"; color: colours.dark_muted; anchors.verticalCenter: parent.verticalCenter }
                        Rectangle {  // 1 · 2 · 4, side by side.
                            width: choices.width + 2; height: 36
                            radius: 8; color: "transparent"
                            border.color: bookView.edge
                            clip: true
                            Row {
                                id: choices
                                x: 1; y: 1
                                Repeater {
                                    model: page.book.templates
                                    AbstractButton {
                                        required property var modelData
                                        width: 44; height: 34
                                        focusPolicy: Qt.NoFocus
                                        hoverEnabled: true
                                        readonly property bool chosen: modelData.key === page.book.template
                                        ToolTip.visible: hovered
                                        ToolTip.text: modelData.label === "1" ? "Une photo par page"
                                                      : modelData.label + " photos par page"
                                        ToolTip.delay: 600
                                        background: Rectangle { color: parent.chosen ? colours.dark_text : "transparent" }
                                        contentItem: Txt {
                                            text: modelData.label
                                            horizontalAlignment: Text.AlignHCenter
                                            color: parent.chosen ? colours.dark_bg : colours.dark_text
                                            font.pixelSize: page.display.fontSize - 1
                                            font.weight: parent.chosen ? Font.Bold : Font.Normal
                                        }
                                        onClicked: page.book.setTemplate(modelData.key)
                                    }
                                }
                            }
                        }
                    }
                    Row {
                        spacing: 8
                        CardButton {
                            id: outButton
                            text: page.outputs.busy ? "Arrêter" : "Sortir ▾"
                            edgeColour: bookView.edge
                            tip: page.outputs.busy ? page.outputs.state
                                 : "En faire un PDF, l'imprimer, ou une page Web"
                            onClicked: page.outputs.busy ? page.outputs.stop()
                                       : outMenu.show(page.book.outputMenu(), outButton, false)
                        }
                        CardButton {
                            text: page.book.kept !== "" ? page.book.kept : page.book.keepText
                            enabled: page.book.kept === ""
                            edgeColour: bookView.edge
                            tip: "Garder ce livre avec l'album : sa mise en pages, ses chapitres"
                            onClicked: page.book.keep()
                        }
                        CardButton { text: "Annuler"; edgeColour: bookView.edge; enabled: page.canUndo; tip: page.undoTip
                                     onClicked: page.undo() }
                        CardButton { text: "Fermer"; edgeColour: bookView.edge; tip: "Revenir aux vignettes (Échap)"
                                     onClicked: page.book.close() }
                    }
                }
            }

            // -- the arrows and the spread -------------------------------------------
            RowLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.margins: 20
                spacing: 16
                CardButton {
                    text: "‹"; size: 28
                    fill: "#2A2A27"; edgeColour: "transparent"
                    Layout.preferredWidth: 48; Layout.preferredHeight: 96
                    enabled: page.book.canBack
                    tip: "Pages précédentes (←)"
                    onClicked: page.book.previous()
                }
                Item {
                    id: desk
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    // Two pages side by side, as large as the desk allows.
                    readonly property real pageH: Math.min(height, width / 2 / bookView.ratio)
                    readonly property real pageW: pageH * bookView.ratio
                    Row {
                        anchors.centerIn: parent
                        Repeater {
                            model: page.book.pages
                            delegate: Rectangle {
                                id: sheet
                                required property var modelData
                                required property int index
                                width: desk.pageW; height: desk.pageH
                                color: bookView.paper
                                // The fold between the two pages.
                                Rectangle {
                                    visible: sheet.index === 0 && page.book.pages.length > 1
                                    anchors.right: parent.right; anchors.top: parent.top; anchors.bottom: parent.bottom
                                    width: 14
                                    gradient: Gradient {
                                        orientation: Gradient.Horizontal
                                        GradientStop { position: 0; color: "#00000000" }
                                        GradientStop { position: 1; color: "#22000000" }
                                    }
                                }
                                Repeater {
                                    model: sheet.modelData.frames
                                    delegate: Item {
                                        id: frame
                                        required property var modelData
                                        readonly property var f: modelData
                                        x: f.x * sheet.width; y: f.y * sheet.height
                                        width: f.w * sheet.width; height: f.h * sheet.height
                                        Image {
                                            id: picture
                                            visible: frame.f.kind === "photo"
                                            anchors.fill: parent
                                            // Whole, on its cell's foot (its caption just under it), or filling its cell.
                                            fillMode: frame.f.fill ? Image.PreserveAspectCrop : Image.PreserveAspectFit
                                            verticalAlignment: frame.f.fill ? Image.AlignVCenter : Image.AlignBottom
                                            clip: frame.f.fill === true
                                            asynchronous: true
                                            sourceSize: Qt.size(Math.ceil(width * Screen.devicePixelRatio / 200) * 200,
                                                                Math.ceil(height * Screen.devicePixelRatio / 200) * 200)
                                            source: frame.f.kind === "photo" ? (frame.f.image || "") : ""
                                        }
                                        Txt {  // A file without a picture: its name.
                                            anchors.centerIn: parent
                                            visible: frame.f.kind === "photo" && !frame.f.image
                                            text: frame.f.name || ""
                                            color: "#8A877F"
                                        }
                                        Txt {  // A caption, or the chapter's title.
                                            visible: frame.f.kind !== "photo"
                                            anchors.fill: parent
                                            text: frame.f.text || ""
                                            color: bookView.ink
                                            wrapMode: Text.Wrap
                                            elide: Text.ElideRight
                                            horizontalAlignment: Text.AlignHCenter
                                            verticalAlignment: frame.f.kind === "chapter" ? Text.AlignBottom : Text.AlignTop
                                            font.italic: frame.f.kind === "caption"
                                            font.weight: frame.f.kind === "chapter" ? Font.Bold : Font.Normal
                                            // Sized by the page: a book keeps its proportions.
                                            font.pixelSize: Math.max(9, sheet.height * (frame.f.kind === "chapter" ? 0.034 : 0.022))
                                        }
                                        MouseArea {
                                            anchors.fill: parent
                                            enabled: page.book.captionable && frame.f.path !== ""
                                            cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
                                            ToolTip.visible: enabled && containsMouse && frame.f.kind === "photo"
                                            ToolTip.text: "Écrire sa légende"
                                            ToolTip.delay: 800
                                            hoverEnabled: true
                                            onClicked: page.book.caption(frame.f.path)
                                        }
                                    }
                                }
                            }
                        }
                    }
                    Repeater {  // The next spread, read before its turn.
                        model: page.book.ahead
                        Image { visible: false; asynchronous: true; source: modelData
                                sourceSize: Qt.size(400, 400) }
                    }
                }
                MenuPopup { id: outMenu; menuWidth: 300 }
                CardButton {
                    text: "›"; size: 28
                    fill: "#2A2A27"; edgeColour: "transparent"
                    Layout.preferredWidth: 48; Layout.preferredHeight: 96
                    enabled: page.book.canOn
                    tip: "Pages suivantes (→)"
                    onClicked: page.book.next()
                }
            }

            // -- the band across the bottom --------------------------------------------
            Item {
                Layout.fillWidth: true
                Layout.preferredHeight: 52
                Rectangle { anchors.top: parent.top; width: parent.width; height: 1; color: bookView.line }
                Txt {  // While a PDF or a Web page is written.
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.right: parent.right; anchors.rightMargin: 20
                    visible: page.outputs.busy
                    text: page.outputs.state
                    color: colours.dark_text
                    font.weight: Font.DemiBold
                }
                Txt {
                    anchors.verticalCenter: parent.verticalCenter
                    x: 20
                    color: colours.dark_muted
                    text: "← → tourner les pages · Échap fermer"
                          + (page.book.captionable ? " · un clic sur une photo écrit sa légende" : "")
                }
            }
        }
    }
}
