// « Mise en page » (docs/05 A15, step V4c): the book's page made from a few
// choices, as in a photo collage — a template (the book's, the person's),
// a pattern from the gallery, the photos whole or filling their cell, the
// space between them, margins, captions, the chapter's title — and
// « Garder ce gabarit… ». Python (quick/book.py) decides; this draws the
// choices and passes clicks on.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: panel
    property color edge
    property color line
    color: colours.dark_bg
    Rectangle { anchors.left: parent.left; width: 1; height: parent.height; color: panel.line }

    // One choice among a few, side by side.
    component Choice: Rectangle {
        id: choice
        property string name
        property var options: []  // [{value, label}]
        Layout.fillWidth: true
        height: 36; radius: 8 * theme.round; color: "transparent"
        border.color: panel.edge
        clip: true
        Row {
            x: 1; y: 1
            Repeater {
                model: choice.options
                AbstractButton {
                    required property var modelData
                    width: (choice.width - 2) / choice.options.length; height: 34
                    focusPolicy: Qt.NoFocus
                    readonly property bool chosen: page.book.choices[choice.name] === modelData.value
                    background: Rectangle { color: parent.chosen ? colours.dark_text : "transparent" }
                    contentItem: Txt {
                        text: modelData.label
                        horizontalAlignment: Text.AlignHCenter
                        elide: Text.ElideRight
                        color: parent.chosen ? colours.dark_bg : colours.dark_text
                        font.pixelSize: page.display.fontSize - 1
                        font.weight: parent.chosen ? Font.Bold : Font.Normal
                    }
                    onClicked: page.book.choose(choice.name, modelData.value)
                }
            }
        }
    }
    component Heading: Txt {
        color: colours.dark_muted
        font.pixelSize: page.display.fontSize - 2
        font.capitalization: Font.AllUppercase
        font.letterSpacing: 0.6
        Layout.topMargin: 10
    }

    // Always in sight, under the choices.
    Item {
        id: foot
        anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
        anchors.leftMargin: 1
        height: 68
        Rectangle { width: parent.width; height: 1; color: panel.line }
        CardButton {
            anchors.fill: parent; anchors.margins: 16
            text: "Garder ce gabarit…"
            enabled: page.book.template === ""
            edgeColour: panel.edge
            tip: enabled ? "Lui donner un nom : il sera proposé pour les prochains livres"
                 : "Ces choix sont déjà le gabarit « " + page.book.templateName + " »"
            onClicked: page.book.keepTemplate()
        }
    }

    Flickable {
        anchors.left: parent.left; anchors.right: parent.right
        anchors.top: parent.top; anchors.bottom: foot.top
        anchors.leftMargin: 1
        contentHeight: body.implicitHeight + 40
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar {}

        ColumnLayout {
            id: body
            x: 20; y: 20
            width: panel.width - 40
            spacing: 8

            Heading { text: "S'applique à"; Layout.topMargin: 0 }
            RowLayout {
                spacing: 6
                CardButton {
                    text: "Tout le livre"
                    fill: page.book.scope < 0 ? colours.dark_text : "transparent"
                    ink: page.book.scope < 0 ? colours.dark_bg : colours.dark_text
                    edgeColour: panel.edge
                    onClicked: page.book.wholeBook()
                }
                CardButton {
                    text: page.book.scope < 0 ? "Une page…" : page.book.scopeText
                    enabled: page.book.scope >= 0
                    fill: page.book.scope >= 0 ? colours.dark_text : "transparent"
                    ink: page.book.scope >= 0 ? colours.dark_bg : colours.dark_text
                    edgeColour: panel.edge
                    tip: "Cliquez sur une page du livre pour lui donner sa propre mise en page"
                }
            }
            CardButton {
                visible: page.book.pageOwn
                text: "Comme le reste du livre"
                edgeColour: panel.edge
                onClicked: page.book.likeTheBook()
            }

            Heading { text: "Gabarit" }
            Txt { text: page.book.templateName; color: colours.dark_text; font.weight: Font.Bold
                  Layout.fillWidth: true; elide: Text.ElideRight }
            Flow {
                Layout.fillWidth: true
                spacing: 6
                Repeater {
                    model: page.book.templates
                    CardButton {
                        required property var modelData
                        text: modelData.label
                        fill: modelData.chosen ? colours.dark_text : "transparent"
                        ink: modelData.chosen ? colours.dark_bg : colours.dark_text
                        edgeColour: panel.edge
                        onClicked: page.book.chooseTemplate(modelData.key)
                    }
                }
            }
            RowLayout {  // For a template of the person's, chosen.
                visible: page.book.templates.some(t => t.own && t.chosen)
                spacing: 6
                CardButton { text: "Renommer…"; edgeColour: panel.edge
                             onClicked: page.book.renameTemplate(page.book.template) }
                CardButton { text: "Supprimer"; edgeColour: panel.edge
                             tip: "Le gabarit seulement : aucune photo n'est touchée"
                             onClicked: page.book.deleteTemplate(page.book.template) }
            }

            Heading { text: "Disposition" }
            Grid {
                columns: 4
                spacing: 8
                Repeater {
                    model: page.book.patterns
                    AbstractButton {
                        required property var modelData
                        readonly property bool chosen: page.book.choices.pattern === modelData.key
                        width: 64; height: 64 / 0.707 * 0.8
                        focusPolicy: Qt.NoFocus
                        hoverEnabled: true
                        background: Rectangle {
                            color: "#FBFAF7"
                            radius: 3
                            border.width: parent.chosen ? 3 : (parent.hovered ? 2 : 0)
                            border.color: parent.chosen ? "#E0A43A" : colours.dark_muted
                        }
                        Repeater {
                            model: modelData.cells
                            Rectangle {
                                required property var modelData
                                x: modelData.x * parent.width; y: modelData.y * parent.height
                                width: modelData.w * parent.width; height: modelData.h * parent.height
                                color: "#8F8C84"
                            }
                        }
                        onClicked: page.book.choose("pattern", modelData.key)
                    }
                }
            }

            Heading { text: "Photos" }
            Choice { name: "fill"; options: [{value: false, label: "Entières"}, {value: true, label: "Remplir la case"}] }
            Heading { text: "Espace entre les photos" }
            Choice { name: "spacing"; options: [{value: "none", label: "Aucun"}, {value: "fine", label: "Fin"},
                                                {value: "wide", label: "Large"}] }
            Heading { text: "Marges" }
            Choice { name: "margin"; options: [{value: "narrow", label: "Étroites"}, {value: "normal", label: "Normales"},
                                               {value: "wide", label: "Larges"}] }
            Heading { text: "Légendes sous les photos" }
            Choice { name: "captions"; options: [{value: true, label: "Oui"}, {value: false, label: "Non"}] }
            Heading { text: "Titre du chapitre" }
            Choice { name: "titles"; options: [{value: true, label: "Oui"}, {value: false, label: "Non"}] }

        }
    }
}
