// An old print: its white margin, its edge cut in waves.
import QtQuick

BorderImage {
    source: theme.pieces + "deckle.png"
    border { left: 12; right: 12; top: 12; bottom: 12 }
    horizontalTileMode: BorderImage.Round; verticalTileMode: BorderImage.Round
}
