// « En grand », a display of the page (docs/maquette/VueEnGrand.html): in the
// grid's place, in the page's charter. Two levels only, as in the grid: each
// photo has the grid's marks (round mark, blue frame when checked, the
// current one ringed) and its translucent bar; nothing under it but its
// caption; the checked photos are the bottom bar's. The strip below shows
// the whole sequence. Python (quick/viewer.py) composes the page; this only
// draws it and passes clicks and keys on.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: big
    color: colours.stage
    visible: page.viewer.shown
    focus: visible

    Keys.onPressed: (event) => {
        const v = page.viewer
        if (event.key === Qt.Key_Left) v.previous()
        else if (event.key === Qt.Key_Right) v.next()
        else if (event.key === Qt.Key_Space) v.toggleCurrent()
        else if (event.key === Qt.Key_Delete) v.trashCurrent()
        else if (event.key === Qt.Key_I) v.togglePanel("info")
        else if (event.key === Qt.Key_R) v.editCurrent()
        else if (event.key === Qt.Key_Escape) page.display.setKind("grid")
        else if (event.key === Qt.Key_1) v.setTemplate("one")
        else if (event.key === Qt.Key_2) v.setTemplate("two")
        else if (event.key === Qt.Key_4) v.setTemplate("four")
        else return
        event.accepted = true
    }
    MouseArea { anchors.fill: parent; onPressed: (m) => { big.forceActiveFocus(); m.accepted = false } }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        // -- the head of the stage: what, where, how many at a time, the panels ----
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 50
            color: colours.background
            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: colours.border }
            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 20; anchors.rightMargin: 16
                spacing: 14
                Txt { text: page.viewer.title; font.weight: Font.Bold }
                Txt { text: page.viewer.where; color: colours.muted; Layout.fillWidth: true }
                Txt { text: "Afficher"; color: colours.muted }
                Rectangle {  // 1 · 2 · 4, side by side.
                    implicitWidth: choices.width + 2; implicitHeight: 34
                    radius: 8; color: colours.panel
                    border.color: colours.border_strong
                    clip: true
                    Row {
                        id: choices
                        x: 1; y: 1
                        Repeater {
                            model: page.viewer.templates
                            AbstractButton {
                                width: 42; height: 32
                                focusPolicy: Qt.NoFocus
                                hoverEnabled: true
                                readonly property bool chosen: modelData.key === page.viewer.template
                                ToolTip.visible: hovered
                                ToolTip.text: modelData.label === "1" ? "Une photo à la fois (1)"
                                              : modelData.label + " photos à la fois (" + modelData.label + ")"
                                ToolTip.delay: 600
                                background: Rectangle { color: parent.chosen ? colours.accent_light : "transparent" }
                                contentItem: Txt {
                                    text: modelData.label
                                    horizontalAlignment: Text.AlignHCenter
                                    color: parent.chosen ? colours.accent_dark : colours.muted
                                    font.weight: Font.DemiBold
                                }
                                onClicked: page.viewer.setTemplate(modelData.key)
                            }
                        }
                    }
                }
                Btn {
                    text: "Infos"
                    small: true
                    primary: page.viewer.panel === "info"
                    tip: "Ce que le fichier dit de lui-même (touche I)"
                    onClicked: page.viewer.togglePanel("info")
                }
                Btn {
                    text: "Retoucher"
                    small: true
                    tip: "Retoucher la photo courante (touche R)"
                    onClicked: page.viewer.editCurrent()
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0

            // -- the photos, the arrows over the stage's sides ----------------------
            Item {
                id: stage
                Layout.fillWidth: true
                Layout.fillHeight: true

                Item {
                    id: sheet
                    anchors.fill: parent
                    anchors.leftMargin: 72; anchors.rightMargin: 72
                    anchors.topMargin: 20; anchors.bottomMargin: 12
                    Repeater {
                        model: page.viewer.frames
                        delegate: Item {
                            id: frame
                            required property var modelData
                            readonly property var f: modelData
                            // 24 px between the frames, as in the mockup.
                            x: f.x * (sheet.width + 24); y: f.y * (sheet.height + 24)
                            width: f.w * (sheet.width + 24) - 24; height: f.h * (sheet.height + 24) - 24
                            visible: !f.empty

                            Item {  // Where the photo goes: all but its caption.
                                id: area
                                anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                                anchors.bottom: words.top; anchors.bottomMargin: words.visible ? 10 : 0
                                Image {
                                    id: picture
                                    anchors.fill: parent
                                    anchors.margins: 6  // Room for the ring.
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
                                    color: colours.muted
                                    wrapMode: Text.Wrap
                                    horizontalAlignment: Text.AlignHCenter
                                }
                                MouseArea {
                                    anchors.fill: parent
                                    onClicked: { page.viewer.choose(f.path); big.forceActiveFocus() }
                                }

                                // The photo's marks and bar, on the photo as it is drawn.
                                Item {
                                    id: shot
                                    readonly property bool ready: picture.status === Image.Ready || !f.image
                                    anchors.centerIn: picture
                                    width: f.image ? picture.paintedWidth : Math.min(picture.width, 360)
                                    height: f.image ? picture.paintedHeight : Math.min(picture.height, 240)
                                    visible: ready && width > 0

                                    Rectangle {  // A file without a picture: a card.
                                        anchors.fill: parent
                                        visible: !f.image
                                        color: colours.tile; radius: 10
                                    }
                                    Rectangle {  // Rounded corners: the stage's colour over the photo's corners.
                                        anchors.fill: parent
                                        anchors.margins: -8
                                        radius: 18
                                        color: "transparent"
                                        border.width: 8
                                        border.color: colours.stage
                                    }
                                    Rectangle {  // Checked: the blue frame.
                                        anchors.fill: parent
                                        radius: 10
                                        color: "transparent"
                                        visible: f.checked && f.checkable
                                        border.width: 4
                                        border.color: colours.accent
                                    }
                                    Rectangle {  // The current one, among several: a dark ring outside.
                                        anchors.fill: parent
                                        anchors.margins: -5
                                        radius: 14
                                        color: "transparent"
                                        visible: f.ring
                                        border.width: 2
                                        border.color: colours.text
                                    }

                                    Row {  // Its stars, 0 to 3, unless its bar shows them.
                                        visible: f.stars > 0 && !shot.buttons.some(b => b.showsState)
                                        anchors.left: parent.left; anchors.top: parent.top
                                        anchors.margins: 12
                                        spacing: 1
                                        Repeater {
                                            model: f.stars
                                            Image {
                                                source: "image://icon/favorite/" + colours.star
                                                sourceSize: Qt.size(48, 48)
                                                width: 24; height: 24
                                            }
                                        }
                                    }

                                    // The round mark: one click checks or unchecks.
                                    Rectangle {
                                        visible: f.checkable
                                        anchors.top: parent.top; anchors.right: parent.right
                                        anchors.margins: 12
                                        width: 32; height: 32; radius: 16
                                        color: f.checked ? colours.accent : (markArea.containsMouse ? "#F2FFFFFF" : "#B3FFFFFF")
                                        border.width: f.checked ? 2 : 1.5
                                        border.color: f.checked ? "white" : "#8C5F5F5A"
                                        Image {
                                            visible: f.checked
                                            source: f.checked ? "image://icon/check/white" : ""
                                            anchors.centerIn: parent
                                            sourceSize: Qt.size(40, 40)
                                            width: 20; height: 20
                                        }
                                        MouseArea {
                                            id: markArea
                                            anchors.fill: parent
                                            anchors.margins: -6
                                            hoverEnabled: true
                                            cursorShape: Qt.PointingHandCursor
                                            onClicked: { page.viewer.toggleCheck(f.path); big.forceActiveFocus() }
                                        }
                                    }

                                    // The current photo's bar, as in the grid: the trash
                                    // alone on the left, its other verbs on the right.
                                    readonly property var buttons: f.current ? page.viewer.bar(f.path, f.stars, width) : []
                                    Item {
                                        visible: f.current
                                        anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                                        height: 46
                                        Rectangle { anchors.fill: parent; color: "#8C141412" }
                                        Row {
                                            anchors.left: parent.left; anchors.leftMargin: 6
                                            anchors.verticalCenter: parent.verticalCenter
                                            Repeater {
                                                model: shot.buttons.filter(b => b.side === "left")
                                                BarButton { verb: modelData; path: f.path }
                                            }
                                        }
                                        Row {
                                            anchors.right: parent.right; anchors.rightMargin: 6
                                            anchors.verticalCenter: parent.verticalCenter
                                            Repeater {
                                                model: shot.buttons.filter(b => b.side === "right")
                                                BarButton { verb: modelData; path: f.path; frameWidth: shot.width }
                                            }
                                        }
                                    }
                                }
                            }

                            Txt {  // Its caption in the album shown: a click writes it.
                                id: words
                                anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                                visible: !f.empty && (f.caption || "") !== ""
                                height: visible ? implicitHeight : 0
                                text: f.caption ? "« " + f.caption + " »" : ""
                                color: colours.text
                                font.italic: true
                                wrapMode: Text.Wrap
                                maximumLineCount: 2
                                elide: Text.ElideRight
                                horizontalAlignment: Text.AlignHCenter
                                MouseArea { anchors.fill: parent; onClicked: page.viewer.caption(f.path) }
                            }
                        }
                    }
                    MenuPopup { id: menu; menuWidth: 300 }
                }

                Arrow {
                    anchors.left: parent.left; anchors.leftMargin: 16
                    text: "‹"
                    enabled: page.viewer.canBack
                    tip: "Photos précédentes (←)"
                    onClicked: page.viewer.previous()
                }
                Arrow {
                    anchors.right: parent.right; anchors.rightMargin: 16
                    text: "›"
                    enabled: page.viewer.canOn
                    tip: "Photos suivantes (→)"
                    onClicked: page.viewer.next()
                }
            }

            // -- the Infos panel: one section per trait of the current photo ----------
            Rectangle {
                visible: page.viewer.panel === "info"
                Layout.preferredWidth: 360
                Layout.fillHeight: true
                color: colours.panel
                Rectangle { anchors.left: parent.left; width: 1; height: parent.height; color: colours.border }
                ScrollView {
                    anchors.fill: parent
                    anchors.margins: 18
                    clip: true
                    Column {
                        width: 320
                        spacing: 6
                        Txt { text: "Infos"; font.pixelSize: page.display.fontSize + 2; font.weight: Font.Bold }
                        Txt { text: page.viewer.subject; color: colours.muted; width: 320; elide: Text.ElideMiddle }
                        Repeater {
                            model: page.viewer.info
                            Column {
                                width: 320
                                spacing: 4
                                topPadding: 12
                                Txt { text: modelData.title.toUpperCase(); color: colours.muted
                                      font.pixelSize: page.display.fontSize - 4; font.weight: Font.Bold
                                      font.letterSpacing: 1 }
                                Repeater {
                                    model: modelData.rows
                                    Row {
                                        spacing: 10
                                        Txt { width: modelData.label ? 116 : 0; text: modelData.label
                                              color: colours.muted; wrapMode: Text.Wrap; elide: Text.ElideNone }
                                        Txt { width: modelData.label ? 194 : 320; text: modelData.value
                                              wrapMode: Text.Wrap; elide: Text.ElideNone }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }

        // -- the strip: the whole sequence in small, the grid's marks ------------------
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 92
            color: colours.background
            Rectangle { anchors.top: parent.top; width: parent.width; height: 1; color: colours.border }
            ListView {
                id: strip
                anchors.fill: parent
                anchors.leftMargin: 16; anchors.rightMargin: 16
                orientation: ListView.Horizontal
                spacing: 8
                clip: true
                model: page.viewer.strip
                currentIndex: page.viewer.stripIndex
                highlightFollowsCurrentItem: false
                onCurrentIndexChanged: if (currentIndex >= 0) positionViewAtIndex(currentIndex, ListView.Contain)
                onCountChanged: if (currentIndex >= 0) Qt.callLater(() => positionViewAtIndex(currentIndex, ListView.Center))
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.horizontal: ScrollBar { policy: ScrollBar.AsNeeded }
                delegate: Row {
                    required property int index
                    required property string image
                    required property bool checked
                    required property string day
                    height: strip.height
                    spacing: 8
                    Item {  // The day, before its first photo, read upwards.
                        visible: day !== ""
                        width: 16; height: parent.height
                        Txt {
                            anchors.centerIn: parent
                            width: 64
                            text: day
                            rotation: -90
                            elide: Text.ElideNone
                            horizontalAlignment: Text.AlignHCenter
                            color: colours.muted
                            font.pixelSize: page.display.fontSize - 5
                            font.weight: Font.Bold
                            font.letterSpacing: 1
                        }
                    }
                    Item {
                        width: 72; height: 60
                        anchors.verticalCenter: parent.verticalCenter
                        readonly property bool shown: index === page.viewer.stripIndex
                        Rectangle { anchors.fill: parent; radius: 8; color: colours.tile }
                        Image {
                            anchors.fill: parent
                            source: image
                            visible: image !== ""
                            asynchronous: true
                            fillMode: Image.PreserveAspectCrop
                            sourceSize: Qt.size(144, 120)
                        }
                        Rectangle {  // Rounded corners.
                            anchors.fill: parent; anchors.margins: -6
                            radius: 14; color: "transparent"
                            border.width: 6; border.color: colours.background
                        }
                        Rectangle {
                            anchors.fill: parent; radius: 8; color: "transparent"
                            visible: checked
                            border.width: 3; border.color: colours.accent
                        }
                        Rectangle {
                            visible: checked
                            anchors.top: parent.top; anchors.right: parent.right; anchors.margins: 4
                            width: 16; height: 16; radius: 8
                            color: colours.accent
                            Image { anchors.centerIn: parent; source: "image://icon/check/white"
                                    sourceSize: Qt.size(24, 24); width: 11; height: 11 }
                        }
                        Rectangle {  // The one shown: ringed.
                            anchors.fill: parent; anchors.margins: -4
                            radius: 11; color: "transparent"
                            visible: parent.shown
                            border.width: 2; border.color: colours.text
                        }
                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: { page.viewer.showAt(index); big.forceActiveFocus() }
                        }
                    }
                }
            }
        }
    }

    // A round arrow over the stage's side.
    component Arrow: AbstractButton {
        id: arrow
        property string tip
        anchors.verticalCenter: parent.verticalCenter
        width: 44; height: 44
        focusPolicy: Qt.NoFocus
        hoverEnabled: true
        opacity: enabled ? 1 : 0.35
        ToolTip.visible: hovered
        ToolTip.text: tip
        ToolTip.delay: 600
        background: Rectangle {
            radius: 22
            color: arrow.down ? colours.accent_light : colours.panel
            border.color: arrow.hovered ? colours.accent : colours.border_strong
        }
        contentItem: Txt {
            text: arrow.text
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
            font.pixelSize: 24
        }
    }

    // A button of a photo's bar: one of its verbs ({key, icon, tint, tip});
    // without a key, « … », its menu.
    component BarButton: AbstractButton {
        id: bb
        property var verb
        property string path
        property int frameWidth: 0
        onClicked: {
            if (verb.key) page.viewer.trigger(verb.key, path)
            else menu.show(page.viewer.menu(path, frameWidth), bb, true)
            big.forceActiveFocus()
        }
        width: Math.max(verb.width, 40); height: 38
        hoverEnabled: true
        focusPolicy: Qt.NoFocus
        ToolTip.visible: hovered
        ToolTip.text: verb.tip
        ToolTip.delay: 600
        background: Rectangle { radius: 8; color: bb.hovered ? "#33FFFFFF" : "transparent" }
        contentItem: Item {
            Image {
                anchors.centerIn: parent
                width: 22; height: 22
                source: "image://icon/" + bb.verb.icon + "/" + (bb.verb.tint ? colours[bb.verb.tint] : "white")
                sourceSize: Qt.size(44, 44)
            }
        }
    }
}
