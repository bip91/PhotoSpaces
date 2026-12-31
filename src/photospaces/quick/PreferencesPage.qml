// « Réglages »: cards of lines, by category. All it shows comes from Python (quick/preferences.py).
import QtQuick

SidePage {
    id: prefs
    p: page.preferences
    heading: "Réglages"
    placeholder: "Chercher un réglage : courriel, taille du texte, zip…"
    Repeater {
        model: prefs.p.content
        Column {
            id: card
            required property var modelData
            width: prefs.contentWidth
            spacing: 6
            Txt {
                topPadding: 10
                text: card.modelData.title
                color: colours.muted
                font.pixelSize: page.display.fontSize - 3; font.weight: Font.Bold
                font.capitalization: Font.AllUppercase; font.letterSpacing: 0.8
            }
            Rectangle {
                width: parent.width
                height: rows.height
                radius: 12
                color: colours.panel
                border.color: colours.border
                Column {
                    id: rows
                    width: parent.width
                    Repeater {
                        model: card.modelData.rows
                        PreferenceRow { width: rows.width; first: index === 0 }
                    }
                }
            }
        }
    }
}
