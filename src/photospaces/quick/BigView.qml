// « Voir en grand », after the mockup (docs/maquette/Zoom.dc.html): a dark
// card over the page, in the same window. Python (quick/viewer.py) composes
// the page: its frames, each frame's photo and verbs, the Infos panel; this
// only draws it and passes clicks and keys on.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: big
    color: "#5E5C57"  // The page behind, dimmed.
    visible: page.viewer.shown
    focus: visible

    readonly property color line: "#2E2D2A"
    readonly property color edge: "#4A4944"

    Keys.onPressed: (event) => {
        const v = page.viewer
        if (event.key === Qt.Key_Left) v.previous()
        else if (event.key === Qt.Key_Right) v.next()
        else if (event.key === Qt.Key_Space) v.toggleCurrent()
        else if (event.key === Qt.Key_Delete) v.trashCurrent()
        else if (event.key === Qt.Key_I) v.togglePanel("info")
        else if (event.key === Qt.Key_Escape) v.close()
        else if (event.key === Qt.Key_1) v.setTemplate("one")
        else if (event.key === Qt.Key_2) v.setTemplate("two")
        else if (event.key === Qt.Key_4) v.setTemplate("four")
        else return
        event.accepted = true
    }
    MouseArea { anchors.fill: parent; onPressed: (m) => { big.forceActiveFocus(); m.accepted = false } }

    // A button of the card: outlined (the mockup's), filled when chosen.
    component CardButton: AbstractButton {
        id: cb
        property color fill: "transparent"
        property color ink: colours.dark_text
        property color edgeColour: colours.dark_border
        property string glyph: ""
        property string tip: ""
        property int size: page.display.fontSize
        implicitHeight: 36
        implicitWidth: row.implicitWidth + 28
        hoverEnabled: true
        focusPolicy: Qt.NoFocus
        opacity: enabled ? 1 : 0.4
        ToolTip.visible: tip !== "" && hovered
        ToolTip.text: tip
        ToolTip.delay: 600
        background: Rectangle {
            radius: cb.implicitHeight > 40 ? 10 : 8
            color: cb.hovered && cb.fill === Qt.color("transparent") ? "#2A2A27" : cb.fill
            border.width: cb.edgeColour === Qt.color("transparent") ? 0 : 1
            border.color: cb.edgeColour
        }
        contentItem: Item {
            Row {
                id: row
                anchors.centerIn: parent
                spacing: 8
                Image {
                    visible: cb.glyph !== ""
                    anchors.verticalCenter: parent.verticalCenter
                    width: 20; height: 20
                    sourceSize: Qt.size(40, 40)
                    source: cb.glyph !== "" ? "image://icon/" + cb.glyph : ""
                }
                Txt {
                    visible: cb.text !== ""
                    anchors.verticalCenter: parent.verticalCenter
                    text: cb.text
                    color: cb.ink
                    font.pixelSize: cb.size
                    font.weight: Font.DemiBold
                }
            }
        }
    }

    Rectangle {  // The card.
        anchors.fill: parent
        anchors.margins: 24
        radius: 12
        color: colours.dark_bg
        clip: true

        ColumnLayout {
            anchors.fill: parent
            spacing: 0

            // -- the band across the top: where we are, how many, close ---------
            Item {
                Layout.fillWidth: true
                Layout.preferredHeight: 60
                Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: big.line }
                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 20; anchors.rightMargin: 20
                    spacing: 20
                    Txt { text: page.viewer.title; color: colours.dark_text
                          font.pixelSize: page.display.fontSize; font.weight: Font.Bold }
                    Txt { text: page.viewer.where; color: colours.dark_muted; Layout.fillWidth: true }
                    Row {
                        spacing: 8
                        Txt { text: "Afficher"; color: colours.dark_muted; anchors.verticalCenter: parent.verticalCenter }
                        Rectangle {  // 1 · 2 · 4, side by side.
                            width: choices.width + 2; height: 36
                            radius: 8; color: "transparent"
                            border.color: big.edge
                            clip: true
                            Row {
                                id: choices
                                x: 1; y: 1
                                Repeater {
                                    model: page.viewer.templates
                                    AbstractButton {
                                        width: 44; height: 34
                                        focusPolicy: Qt.NoFocus
                                        hoverEnabled: true
                                        readonly property bool chosen: modelData.key === page.viewer.template
                                        ToolTip.visible: hovered
                                        ToolTip.text: modelData.label === "1" ? "Une photo à la fois (1)"
                                                      : modelData.label + " photos à la fois (" + modelData.label + ")"
                                        ToolTip.delay: 600
                                        background: Rectangle { color: parent.chosen ? colours.dark_text : "transparent" }
                                        contentItem: Txt {
                                            text: modelData.label
                                            horizontalAlignment: Text.AlignHCenter
                                            color: parent.chosen ? colours.dark_bg : colours.dark_text
                                            font.pixelSize: page.display.fontSize - 1
                                            font.weight: parent.chosen ? Font.Bold : Font.Normal
                                        }
                                        onClicked: page.viewer.setTemplate(modelData.key)
                                    }
                                }
                            }
                        }
                    }
                    Row {
                        spacing: 8
                        CardButton {
                            text: "Infos"
                            edgeColour: big.edge
                            fill: page.viewer.panel === "info" ? "#2A2A27" : "transparent"
                            tip: "Ce que le fichier dit de lui-même (touche I)"
                            onClicked: page.viewer.togglePanel("info")
                        }
                        CardButton { text: "Diaporama"; edgeColour: big.edge
                                     tip: "Ces photos en plein écran, une après l'autre, à partir de la photo courante"
                                     onClicked: page.viewer.slideshow() }
                        CardButton { text: "Annuler"; edgeColour: big.edge; enabled: page.canUndo; tip: page.undoTip
                                     onClicked: page.undo() }
                        CardButton { text: "Fermer"; edgeColour: big.edge; tip: "Revenir aux vignettes (Échap)"
                                     onClicked: page.viewer.close() }
                    }
                }
            }

            // -- the arrows and the photos, each with its buttons --------------------
            RowLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.margins: 20
                spacing: 16
                CardButton {
                    text: "‹"; size: 28
                    fill: "#2A2A27"; edgeColour: "transparent"
                    Layout.preferredWidth: 48; Layout.preferredHeight: 96
                    enabled: page.viewer.canBack
                    tip: "Photos précédentes (←)"
                    onClicked: page.viewer.previous()
                }
                Item {
                    id: sheet
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Repeater {
                        model: page.viewer.frames
                        delegate: Item {
                            id: frame
                            required property var modelData
                            readonly property var f: modelData
                            // 16 px between the frames, as in the mockup.
                            x: f.x * (sheet.width + 16); y: f.y * (sheet.height + 16)
                            width: f.w * (sheet.width + 16) - 16; height: f.h * (sheet.height + 16) - 16
                            visible: !f.empty

                            Item {  // The photo, whole.
                                anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                                anchors.bottom: words.top; anchors.bottomMargin: words.visible ? 8 : 0
                                Image {
                                    id: picture
                                    anchors.fill: parent
                                    anchors.margins: 4  // Room for the ring.
                                    fillMode: Image.PreserveAspectFit
                                    asynchronous: true
                                    cache: false
                                    // By steps of 200 px: resizing the window does not read the photo again at each pixel.
                                    sourceSize: Qt.size(Math.ceil(width * Screen.devicePixelRatio / 200) * 200,
                                                        Math.ceil(height * Screen.devicePixelRatio / 200) * 200)
                                    source: f.image || ""
                                }
                                Txt {
                                    anchors.centerIn: parent
                                    width: parent.width - 40
                                    visible: !f.image || picture.status === Image.Error
                                    text: f.image ? "Cette photo ne peut pas être affichée :\n" + f.name
                                                  : f.name + "\n\n« … » puis « Ouvrir » le montre avec l'application habituelle."
                                    color: colours.dark_muted
                                    wrapMode: Text.Wrap
                                    horizontalAlignment: Text.AlignHCenter
                                }
                                Rectangle {  // The current photo: a ring around the photo itself.
                                    anchors.centerIn: picture
                                    width: picture.paintedWidth + 6; height: picture.paintedHeight + 6
                                    visible: f.current && picture.status === Image.Ready
                                    color: "transparent"
                                    radius: 8
                                    border.width: 3
                                    border.color: "#9DB8F2"
                                }
                                MouseArea {
                                    anchors.fill: parent
                                    onClicked: { page.viewer.choose(f.path); big.forceActiveFocus() }
                                }
                            }

                            Txt {  // Its caption in the album shown: a click writes it.
                                id: words
                                anchors.left: parent.left; anchors.right: parent.right
                                anchors.bottom: buttons.top; anchors.bottomMargin: visible ? 10 : 12
                                visible: !f.empty && (f.caption || "") !== ""
                                height: visible ? implicitHeight : 0
                                text: f.caption || ""
                                color: colours.dark_text
                                font.italic: true
                                wrapMode: Text.Wrap
                                maximumLineCount: 2
                                elide: Text.ElideRight
                                horizontalAlignment: Text.AlignHCenter
                                MouseArea { anchors.fill: parent; onClicked: page.viewer.caption(f.path) }
                            }

                            // Its buttons, as Python lays them out for this width
                            // (quick/viewer.py): Cocher, the photo's own verbs by its
                            // traits (the stars, the trash), Retoucher, « … ».
                            RowLayout {
                                id: buttons
                                anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                                height: 52
                                spacing: 10
                                Repeater {
                                    model: f.empty ? [] : page.viewer.buttons(f.path, f.stars, frame.width)
                                    delegate: CardButton {
                                        id: button
                                        readonly property var b: modelData
                                        Layout.preferredHeight: 52
                                        Layout.preferredWidth: b.width
                                        Layout.fillWidth: b.kind === "check"
                                        visible: b.kind !== "check" || f.checkable
                                        text: b.kind === "check" ? (f.checked ? "✓ Cochée" : "Cocher")
                                              : b.kind === "edit" ? "Retoucher" : (b.text || "")
                                        glyph: b.kind === "check" ? (f.checked ? "" : "uncheck_all/" + colours.dark_text)
                                               : b.kind === "verb" ? b.icon + "/" + (b.tint ? colours[b.tint] : colours.dark_text)
                                               : b.kind === "more" ? "dots/" + colours.dark_text : ""
                                        size: b.kind === "check" ? page.display.fontSize + 1 : page.display.fontSize
                                        fill: b.kind !== "check" ? "transparent" : (f.checked ? colours.accent : "#3A3935")
                                        edgeColour: b.kind === "check" ? "transparent" : colours.dark_border
                                        ink: b.kind === "check" ? "white" : colours.dark_text
                                        tip: b.kind === "check" ? "Cocher ou décocher cette photo (Espace)"
                                             : b.kind === "edit" ? "Retoucher cette photo"
                                             : b.kind === "more" ? "Autres actions sur cette photo" : b.tip
                                        onClicked: {
                                            if (b.kind === "check") page.viewer.toggleCheck(f.path)
                                            else if (b.kind === "verb") page.viewer.trigger(b.key, f.path)
                                            else if (b.kind === "edit") page.viewer.edit(f.path)
                                            else menu.show(page.viewer.menu(f.path, frame.width), button, true)
                                        }
                                    }
                                }
                            }
                        }
                    }
                    MenuPopup { id: menu; menuWidth: 300 }
                }
                CardButton {
                    text: "›"; size: 28
                    fill: "#2A2A27"; edgeColour: "transparent"
                    Layout.preferredWidth: 48; Layout.preferredHeight: 96
                    enabled: page.viewer.canOn
                    tip: "Photos suivantes (→)"
                    onClicked: page.viewer.next()
                }

                // The Infos panel: one section per trait of the current photo.
                Rectangle {
                    visible: page.viewer.panel === "info"
                    Layout.preferredWidth: 340
                    Layout.fillHeight: true
                    radius: 12
                    color: "#2A2A27"
                    ScrollView {
                        anchors.fill: parent
                        anchors.margins: 16
                        clip: true
                        Column {
                            width: 300
                            spacing: 6
                            Txt { text: "Infos"; color: colours.dark_text; font.pixelSize: page.display.fontSize + 2
                                  font.weight: Font.Bold }
                            Txt { text: page.viewer.subject; color: colours.dark_muted; width: 300 }
                            Repeater {
                                model: page.viewer.info
                                Column {
                                    width: 300
                                    spacing: 4
                                    topPadding: 10
                                    Txt { text: modelData.title; color: colours.dark_text; font.weight: Font.Bold }
                                    Repeater {
                                        model: modelData.rows
                                        Row {
                                            spacing: 10
                                            Txt { width: modelData.label ? 110 : 0; text: modelData.label
                                                  color: colours.dark_muted; wrapMode: Text.Wrap; elide: Text.ElideNone }
                                            Txt { width: modelData.label ? 180 : 300; text: modelData.value
                                                  color: colours.dark_text; wrapMode: Text.Wrap; elide: Text.ElideNone }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }

            // -- the band across the bottom: the keys, the checks ---------------------
            Item {
                Layout.fillWidth: true
                Layout.preferredHeight: 64
                Rectangle { anchors.top: parent.top; width: parent.width; height: 1; color: big.line }
                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 20; anchors.rightMargin: 20
                    spacing: 24
                    Txt {
                        Layout.fillWidth: true
                        text: "Clavier, en option : ← → naviguer · Espace cocher · Suppr corbeille · I infos · Ctrl-Z annuler"
                        color: colours.dark_muted
                    }
                    Txt { text: page.viewer.counts; color: colours.dark_muted }
                }
            }
        }
    }
}
