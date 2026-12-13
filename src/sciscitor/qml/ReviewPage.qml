import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts


// The review page: one point at a time, chosen by when it is due rather than
// by chance. The answer half of the page is one large button until it is
// pressed, and the answer in its place afterwards; there is no way back to the
// button. Each rating is kept and decides when the point returns. Once nothing
// is due the page waits: a point coming back within the half hour counts down
// and appears by itself, a later one is named instead of waited for, and the
// button below asks again at once. Start is what puts the first question on
// screen, so a page switched to by accident spoils nothing.
Item {
    id: page

    // Muted text colour, handed down by the window so all pages match.
    property color mutedColor: "#808080"

    // Moving on scrolls back to the top: the next question starts unread.
    function rate(rating) {
        backend.rateReview(rating)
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

                // A data file that could not be opened holds nothing, but it
                // is not empty: the reason stands in place of the invitation.
                Label {
                    Layout.fillWidth: true
                    visible: backend.dataError.length > 0
                    text: qsTr("The data file could not be opened: %1").arg(backend.dataError)
                    color: "#b3261e"
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.Wrap
                }

                Label {
                    Layout.fillWidth: true
                    visible: !backend.reviewReady && backend.dataError.length === 0
                    text: qsTr("The library is empty. Save a few points on the Extract page first.")
                    color: page.mutedColor
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.Wrap
                }

                // How much there is to do, known before the first question.
                // The words live here so a language change reaches them.
                Label {
                    Layout.fillWidth: true
                    visible: backend.reviewReady && backend.dataError.length === 0
                    text: backend.reviewDue === 0
                          ? qsTr("Nothing is due right now.")
                          : qsTr("%n point(s) due", "", backend.reviewDue)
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

        // With every due point answered the page waits for the next one: near
        // enough and it counts down, further off and it says when to return.
        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            visible: backend.reviewWaiting
            spacing: 12

            Item {
                Layout.fillHeight: true
            }

            Label {
                Layout.fillWidth: true
                visible: backend.reviewCountdown.length > 0
                text: qsTr("Next point in %1").arg(backend.reviewCountdown)
                font.pixelSize: 24
                horizontalAlignment: Text.AlignHCenter
            }

            Label {
                Layout.fillWidth: true
                visible: backend.reviewCountdown.length === 0
                text: qsTr("The next point is due in about %1.").arg(backend.reviewNextDue)
                color: page.mutedColor
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.Wrap
            }

            Button {
                Layout.alignment: Qt.AlignHCenter
                text: qsTr("Take one now")
                onClicked: backend.takeReviewNow()
            }

            Item {
                Layout.fillHeight: true
            }
        }

        // The two halves scroll on their own, so a long answer cannot push the
        // question out of sight, nor a long question the answer.
        Flickable {
            id: questionView
            Layout.fillWidth: true
            Layout.fillHeight: true
            visible: backend.reviewStarted && !backend.reviewWaiting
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
            visible: backend.reviewStarted && !backend.reviewWaiting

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
            visible: backend.reviewStarted && !backend.reviewWaiting
            spacing: 8

            Button {
                Layout.fillWidth: true
                text: qsTr("Remember")
                enabled: backend.reviewRevealed
                onClicked: page.rate("remember")
            }

            Button {
                Layout.fillWidth: true
                text: qsTr("Unsure")
                enabled: backend.reviewRevealed
                onClicked: page.rate("unsure")
            }

            Button {
                Layout.fillWidth: true
                text: qsTr("Forgot")
                enabled: backend.reviewRevealed
                onClicked: page.rate("forgot")
            }
        }

        // What the last rating did to its point, and why it could not be kept.
        // The gap is left out while the page waits: the countdown above says
        // the same thing about the same point.
        Label {
            Layout.fillWidth: true
            visible: backend.reviewNotice.length > 0
            text: backend.reviewNotice
            color: "#b3261e"
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.Wrap
        }

        Label {
            Layout.fillWidth: true
            visible: backend.reviewStarted
                     && !backend.reviewWaiting
                     && backend.reviewNotice.length === 0
                     && backend.reviewFeedback.length > 0
            text: backend.reviewFeedback
            color: page.mutedColor
            horizontalAlignment: Text.AlignHCenter
        }
    }
}
