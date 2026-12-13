import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts


// The review page: one point at a time. The answer half of the page is one
// large button until it is pressed, and the answer in its place afterwards;
// there is no way back to the button. The three ratings only move on to the
// next point -- what was said is not recorded yet. Start is what puts the
// first question on screen, so a page switched to by accident spoils nothing.
Item {
    id: page

    // Muted text colour, handed down by the window so all pages match.
    property color mutedColor: "#808080"

    // Moving on scrolls back to the top: the next question starts unread.
    function rate() {
        backend.rateReview()
        questionView.contentY = 0
        answerView.contentY = 0
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 8

        // Before Start the page is an invitation and nothing else; the halves
        // and the buttons only take room once there is a point to show.
        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true
            visible: !backend.reviewStarted

            ColumnLayout {
                anchors.centerIn: parent
                width: Math.min(parent.width, 420)
                spacing: 12

                // A library that could not be opened holds nothing, but it is
                // not empty: the reason stands in place of the invitation.
                Label {
                    Layout.fillWidth: true
                    visible: backend.libraryError.length > 0
                    text: qsTr("The knowledge library could not be opened: %1").arg(backend.libraryError)
                    color: "#b3261e"
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.Wrap
                }

                Label {
                    Layout.fillWidth: true
                    visible: !backend.reviewReady && backend.libraryError.length === 0
                    text: qsTr("The library is empty. Save a few points on the Extract page first.")
                    color: page.mutedColor
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.Wrap
                }

                Button {
                    Layout.alignment: Qt.AlignHCenter
                    text: qsTr("Start")
                    enabled: backend.reviewReady
                    onClicked: backend.startReview()
                }
            }
        }

        // The two halves scroll on their own, so a long answer cannot push the
        // question out of sight, nor a long question the answer.
        Flickable {
            id: questionView
            Layout.fillWidth: true
            Layout.fillHeight: true
            visible: backend.reviewStarted
            clip: true
            contentWidth: width
            contentHeight: questionLabel.implicitHeight
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar {}

            Label {
                id: questionLabel
                width: questionView.width
                text: backend.reviewQuestion
                font.bold: true
                font.pixelSize: 18
                wrapMode: Text.Wrap
            }
        }

        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true
            visible: backend.reviewStarted

            Button {
                anchors.fill: parent
                visible: !backend.reviewRevealed
                text: qsTr("Show answer")
                onClicked: backend.revealReview()
            }

            Flickable {
                id: answerView
                anchors.fill: parent
                visible: backend.reviewRevealed
                clip: true
                contentWidth: width
                contentHeight: answerLabel.implicitHeight
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar {}

                Label {
                    id: answerLabel
                    width: answerView.width
                    text: backend.reviewAnswer
                    color: page.mutedColor
                    wrapMode: Text.Wrap
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            visible: backend.reviewStarted
            spacing: 8

            // None of the three reaches further than the next question yet.
            Button {
                Layout.fillWidth: true
                text: qsTr("Remember")
                enabled: backend.reviewRevealed
                onClicked: page.rate()
            }

            Button {
                Layout.fillWidth: true
                text: qsTr("Unsure")
                enabled: backend.reviewRevealed
                onClicked: page.rate()
            }

            Button {
                Layout.fillWidth: true
                text: qsTr("Forgot")
                enabled: backend.reviewRevealed
                onClicked: page.rate()
            }
        }
    }
}
