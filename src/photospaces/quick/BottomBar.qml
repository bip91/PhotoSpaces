// The bar across the bottom: the checks and their tools on the left; on the
// right « Que faire ? » and « Répéter », then the verbs (an icon, a word);
// the trash always on the right.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: bar
    property SuggestionList suggestions
    property alias actionInput: what
    readonly property bool listShown: page.suggestions.mode === "action"
    readonly property bool some: page.checks.count > 0

    color: colours.panel
    implicitHeight: content.implicitHeight + 22
    Rectangle { width: parent.width; height: 1; color: colours.border }

    RowLayout {
        id: content
        anchors.fill: parent
        anchors.leftMargin: 20; anchors.rightMargin: 20
        anchors.topMargin: 12; anchors.bottomMargin: 10
        spacing: 18

        ColumnLayout {
            Layout.minimumWidth: 230
            Layout.fillWidth: false  // A layout in a layout stretches by default.
            Layout.alignment: Qt.AlignTop
            spacing: 2
            Txt { text: page.checks.text; font.pixelSize: page.display.fontSize; font.weight: Font.Bold
                  Layout.fillWidth: true }
            RowLayout {
                visible: page.checks.outsideText !== ""
                spacing: 8
                Txt { text: page.checks.outsideText; color: colours.warning_text; font.pixelSize: page.display.fontSize - 2 }
                Txt {
                    visible: page.actions.item("show_checked").shown
                    text: "les voir"
                    color: colours.accent
                    font.underline: true
                    font.pixelSize: page.display.fontSize - 2
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                                onClicked: page.showChecked() }
                }
            }
            // The tools of the checks, where photos are checkable; in the
            // trash, putting everything back (each action knows where it is).
            RowLayout {
                spacing: 2
                ActionTool { verb: page.actions.item("check_all") }
                ActionTool { verb: page.actions.item("invert") }
                ActionTool { verb: page.actions.item("clear") }
                ActionTool { verb: page.actions.item("restore_all") }
            }
        }
        Rectangle { Layout.fillHeight: true; Layout.preferredWidth: 1; color: colours.border }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            RowLayout {
                spacing: 8
                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: Math.max(38, what.implicitHeight + 6)
                    radius: 10
                    color: colours.background
                    border.width: what.activeFocus ? 2 : 1
                    border.color: what.activeFocus ? colours.accent : colours.border
                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 12; anchors.rightMargin: 10
                        Txt { text: "›"; color: colours.accent; font.pixelSize: 20; font.weight: Font.Bold }
                        TextField {
                            id: what
                            Layout.fillWidth: true
                            font.family: "Inter"; font.pixelSize: page.display.fontSize - 1
                            color: colours.text
                            placeholderText: "Que faire ? Tapez : album, corbeille, grand…"
                            placeholderTextColor: colours.muted
                            selectByMouse: true
                            background: null
                            Accessible.name: "Que faire ?"
                            onTextEdited: page.actions.typed(text, false)
                            onPressed: if (!bar.listShown) page.actions.typed(text, true)
                            onActiveFocusChanged: if (!activeFocus && bar.listShown) page.suggestions.hide()
                            Keys.onPressed: (event) => {
                                if (event.key === Qt.Key_Down || event.key === Qt.Key_Up) {
                                    if (bar.listShown) bar.suggestions.move(event.key === Qt.Key_Down ? 1 : -1)
                                    else page.actions.typed(text, true)
                                    event.accepted = true
                                } else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) {
                                    if (bar.listShown && bar.suggestions.currentIndex >= 0)
                                        text = page.suggestions.choose(bar.suggestions.currentIndex)
                                    event.accepted = true
                                } else if (event.key === Qt.Key_Escape) {
                                    if (bar.listShown) page.suggestions.hide(); else text = ""
                                    event.accepted = true
                                }
                            }
                        }
                        Txt { text: "Ctrl K"; color: colours.muted; font.pixelSize: 12 }
                    }
                }
                // « Répéter : <the last action> », on the photos checked now;
                // its arrow lists the other recent ones.
                Row {
                    Layout.maximumWidth: 360
                    Btn {
                        id: repeatButton
                        width: Math.min(implicitWidth, 320)
                        implicitHeight: 38
                        text: page.actions.repeatText
                        enabled: page.actions.canRepeat
                        tip: page.actions.repeatTip
                        onClicked: page.actions.repeat()
                    }
                    Btn {
                        id: repeatArrow
                        implicitHeight: 38
                        implicitWidth: 30
                        text: "▾"
                        tip: "Les autres actions récentes"
                        onClicked: repeatMenu.show(page.actions.repeatMenu(), repeatArrow, true)
                        MenuPopup { id: repeatMenu }
                    }
                }
            }
            RowLayout {
                spacing: 2
                Tool {
                    id: nameTool
                    // The faces checked (tab « Étiquettes »): who they are.
                    visible: page.actions.item("name_new").shown; enabled: bar.some
                    text: "Nommer ▾"; glyph: "person"
                    tip: "Dire qui est sur les visages cochés : une personne déjà nommée, ou une nouvelle"
                    onClicked: nameMenu.show(page.actions.nameMenu(), nameTool, true)
                    MenuPopup { id: nameMenu }
                }
                Tool {
                    id: thingTool
                    // The photos checked (tab « Étiquettes », « Objets »): what they show.
                    visible: page.actions.item("confirm_thing").shown; enabled: bar.some
                    text: "C'est ▾"; glyph: "check"
                    tip: "Les photos cochées montrent bien ce qui est proposé, ou autre chose"
                    onClicked: thingMenu.show(page.actions.thingMenu(), thingTool, true)
                    MenuPopup { id: thingMenu; menuWidth: 300 }
                }
                Tool {
                    id: placeTool
                    // The photos checked (tab « Étiquettes », « Lieux »): where they were taken.
                    visible: page.shownKind === "places"; enabled: bar.some
                    text: "Localiser ▾"; glyph: "place"
                    tip: "Dire où les photos cochées ont été prises : un lieu connu, ou un nouveau"
                    onClicked: placeMenu.show(page.actions.placeMenu(), placeTool, true)
                    MenuPopup { id: placeMenu; menuWidth: 320 }
                }
                ActionTool { verb: page.actions.item("locate_proposed"); visible: page.shownKind === "places" && verb.shown }
                ActionTool { verb: page.actions.item("unlocate"); visible: page.shownKind === "places" && verb.shown }
                Tool {
                    id: eventTool
                    // The photos checked (tab « Étiquettes », « Événements »): the moment they show.
                    visible: page.shownKind === "events"; enabled: bar.some
                    text: "Événement ▾"; glyph: "calendar"
                    tip: "Mettre les photos cochées dans un événement, ou en créer un"
                    onClicked: eventMenu.show(page.actions.eventMenu(), eventTool, true)
                    MenuPopup { id: eventMenu; menuWidth: 320 }
                }
                ActionTool { verb: page.actions.item("event_proposed"); visible: page.shownKind === "events" && verb.shown }
                ActionTool { verb: page.actions.item("event_refuse"); visible: page.shownKind === "events" && verb.shown }
                ActionTool { verb: page.actions.item("event_remove"); visible: page.shownKind === "events" && verb.shown }
                ActionTool { verb: page.actions.item("refuse_thing") }
                ActionTool { verb: page.actions.item("confirm_person") }
                ActionTool { verb: page.actions.item("not_person") }
                ActionTool { verb: page.actions.item("unidentify") }
                ActionTool { verb: page.actions.item("face_photo") }
                Tool {
                    id: seeTool
                    // The presentations: the photos checked, or else those of the view.
                    visible: page.actions.item("slideshow").shown
                    text: "Voir ▾"; glyph: "large"
                    tip: "Présenter les photos cochées, ou toutes celles de la vue : diaporama, livre"
                    onClicked: seeMenu.show(page.actions.seeMenu(), seeTool, true)
                    MenuPopup { id: seeMenu }
                }
                ActionTool { verb: page.actions.item("rate") }
                Tool {
                    id: albumTool
                    // Offered where its photos can join an album (trait Member).
                    visible: page.actions.item("album_new").shown; enabled: bar.some
                    text: "Album ▾"; glyph: "album"
                    tip: "Ajouter les photos cochées à un album, ou en créer un"
                    onClicked: albumMenu.show(page.actions.albumMenu(), albumTool, true)
                    MenuPopup { id: albumMenu }
                }
                ActionTool { verb: page.actions.item("album_remove") }
                Tool {
                    id: moreTool
                    text: "Autres ▾"; glyph: "dots"; tip: "Toutes les actions, par thème"
                    onClicked: moreMenu.show(page.actions.allMenu(), moreTool, true)
                    MenuPopup { id: moreMenu; menuWidth: 400 }
                }
                Item { Layout.fillWidth: true }
                ActionTool { verb: page.actions.item("trash"); tint: colours.trash_dark }
                ActionTool { verb: page.actions.item("empty_trash"); tint: colours.trash_dark }
            }
        }
    }
}
