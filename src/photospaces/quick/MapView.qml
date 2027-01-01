// « Carte » (docs/05, « La vue carte »): the photos checked, or those of the
// view, on OpenStreetMap, one point per place with its latest photo, its
// name and how many. Over the page in the same window, like the big view,
// but in the page's own charter. Python (quick/mapview.py) decides the
// points and where to look; this only draws them and passes clicks on.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtLocation
import QtPositioning

Rectangle {
    id: view
    color: colours.panel
    visible: page.map.shown
    focus: visible
    Keys.onEscapePressed: page.map.close()
    MouseArea { anchors.fill: parent; onPressed: (m) => { view.forceActiveFocus(); m.accepted = false } }

    Rectangle {  // The card.
        anchors.fill: parent
        color: colours.panel
        clip: true

        ColumnLayout {
            anchors.fill: parent
            spacing: 0

            // -- the band across the top: what, how many, close -------------------
            Item {
                Layout.fillWidth: true
                Layout.preferredHeight: 60
                Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: colours.border }
                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 20; anchors.rightMargin: 20
                    spacing: 20
                    Txt { text: page.map.title; font.weight: Font.Bold }
                    Txt { text: page.map.where; color: colours.muted; Layout.fillWidth: true }
                    Btn { text: "Tout voir"; tip: "Revenir à tous les lieux"; onClicked: map.fitAll(true) }
                }
            }

            // -- the map ----------------------------------------------------------------
            Map {
                id: map
                Layout.fillWidth: true
                Layout.fillHeight: true
                plugin: Plugin {
                    name: "osm"
                    // Our own tile server, no redirection by qt.io; a generic name; the cache ours.
                    PluginParameter { name: "osm.useragent"; value: "PhotoSpaces" }
                    PluginParameter { name: "osm.mapping.providersrepository.disabled"; value: true }
                    PluginParameter { name: "osm.mapping.custom.host"; value: page.map.tiles }
                    PluginParameter { name: "osm.mapping.cache.directory"; value: page.map.cacheDir }
                    PluginParameter { name: "osm.mapping.highdpi_tiles"; value: false }
                }
                // The last map type of the plugin is the custom one: our host.
                activeMapType: supportedMapTypes[supportedMapTypes.length - 1]
                copyrightsVisible: false  // Ours below, in our words.

                // ``every``: « Tout voir »; else the photos checked, if any are on the map.
                function fitAll(every) {
                    const at = page.map.fit(width, height, every === true)
                    center = QtPositioning.coordinate(at.latitude, at.longitude)
                    zoomLevel = at.zoom
                }
                onWidthChanged: if (view.visible) fitAll()
                // The zoom is also the display zone's slider: each follows the other.
                onZoomLevelChanged: page.map.setZoom(map.zoomLevel)
                Connections {
                    target: page.map
                    function onShownChanged() { if (page.map.shown) Qt.callLater(map.fitAll) }
                    function onRefit() { if (page.map.shown) Qt.callLater(map.fitAll) }
                    function onZoomChanged() {
                        if (Math.abs(map.zoomLevel - page.map.zoom) > 0.01) map.zoomLevel = page.map.zoom
                    }
                }

                // Moved with the mouse: dragging, the wheel, a pinch.
                PinchHandler {
                    id: pinch
                    target: null
                    property real startZoom
                    onActiveChanged: if (active) startZoom = map.zoomLevel
                    onScaleChanged: (delta) => map.zoomLevel = Math.max(2, Math.min(18, startZoom + Math.log2(activeScale)))
                    grabPermissions: PointerHandler.TakeOverForbidden
                }
                WheelHandler {
                    acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
                    property: "zoomLevel"
                    rotationScale: 1 / 120
                }
                DragHandler {
                    target: null
                    onTranslationChanged: (delta) => map.pan(-delta.x, -delta.y)
                }

                MapItemView {
                    model: page.map.points
                    delegate: MapQuickItem {
                        coordinate: QtPositioning.coordinate(modelData.latitude, modelData.longitude)
                        anchorPoint.x: 8
                        anchorPoint.y: pin.height - 4
                        z: hover.hovered ? 2 : 1
                        sourceItem: Item {
                            id: pin
                            width: card.width + 8
                            height: card.height + 12
                            // The point itself: a dot, ringed when only somewhere in its area.
                            Rectangle {
                                x: 2; y: pin.height - 12
                                width: 12; height: 12; radius: 6 * theme.round
                                color: modelData.area ? "transparent" : colours.accent
                                border.color: colours.accent; border.width: modelData.area ? 2 : 0
                            }
                            // Beside it, its card: the latest photo, its name, how many.
                            Rectangle {
                                id: card
                                x: 14; y: 0
                                width: row.implicitWidth + 12
                                height: 56
                                radius: 8 * theme.round
                                color: colours.panel
                                // Its photos checked: the grid's blue frame.
                                border.color: modelData.checked || hover.hovered ? colours.accent : colours.border_strong
                                border.width: modelData.checked ? 3 : (hover.hovered ? 2 : 1)
                                Row {
                                    id: row
                                    x: 4; y: 4
                                    spacing: 8
                                    Rectangle {  // Rounded by a frame of the card's colour, as the tiles.
                                        width: 48; height: 48; radius: 6 * theme.round
                                        color: colours.tile
                                        clip: true
                                        Image {
                                            anchors.fill: parent
                                            source: modelData.image
                                            sourceSize: Qt.size(96, 96)
                                            fillMode: Image.PreserveAspectCrop
                                            asynchronous: true
                                        }
                                    }
                                    Column {
                                        anchors.verticalCenter: parent.verticalCenter
                                        rightPadding: 4
                                        Txt { text: modelData.name; font.weight: Font.DemiBold }
                                        Txt {
                                            text: modelData.count + (modelData.count > 1 ? " photos" : " photo")
                                                  + (modelData.area ? " · quelque part ici" : "")
                                            color: colours.muted
                                            font.pixelSize: page.display.fontSize - 3
                                        }
                                    }
                                }
                                HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor }
                                TapHandler { onTapped: page.map.choose(modelData.place) }
                                ToolTip.visible: hover.hovered
                                ToolTip.text: "Voir ses photos"
                                ToolTip.delay: 600
                            }
                        }
                    }
                }

                // What the map owes: always shown (OpenStreetMap's licence).
                Rectangle {
                    anchors.right: parent.right; anchors.bottom: parent.bottom
                    width: credit.implicitWidth + 12; height: credit.implicitHeight + 6
                    color: "#CCFFFFFF"
                    Txt {
                        id: credit
                        anchors.centerIn: parent
                        text: page.map.attribution
                        font.pixelSize: page.display.fontSize - 4
                        color: colours.muted
                    }
                }
                Txt {  // Nothing to put on it.
                    anchors.centerIn: parent
                    visible: page.map.points.length === 0
                    text: "Aucune de ces photos n'a encore de lieu.\nCochez-en, puis « Localiser… »."
                    horizontalAlignment: Text.AlignHCenter
                    color: colours.text
                    Rectangle { z: -1; anchors.fill: parent; anchors.margins: -12; radius: 8 * theme.round; color: colours.panel }
                }
            }
        }
    }
}
