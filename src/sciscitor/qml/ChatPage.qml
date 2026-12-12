import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts


// The chat page: the transcript above, the prompt under it. Every row comes
// from the backend model, so a streaming answer is drawn while it grows.
Item {
    id: page

    // Muted text colour, handed down by the window so both pages match.
    property color mutedColor: "#808080"

    function send() {
        if (backend.busy) {
            backend.stop()
            return
        }

        const text = promptField.text.trim()
        if (text.length === 0)
            return

        backend.request(text)
        promptField.clear()
        promptField.forceActiveFocus()
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 12

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            Item {
                Layout.fillWidth: true
            }

            Button {
                text: qsTr("New chat")
                enabled: transcript.count > 0
                onClicked: clearDialog.open()
            }
        }

        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true

            ListView {
                id: transcript
                objectName: "transcript"
                anchors.fill: parent
                clip: true
                spacing: 16
                model: backend
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar {}

                // Keeps the newest text in sight, but stops following as soon
                // as the reader scrolls up to read something earlier.
                property bool following: true

                function atEnd() {
                    return contentY + height >= contentHeight - 4
                }

                onContentYChanged: following = atEnd()
                onContentHeightChanged: if (following) positionViewAtEnd()
                onCountChanged: {
                    following = true
                    positionViewAtEnd()
                }

                delegate: MessageBubble {
                    streaming: backend.streamingRow === index
                }
            }

            Label {
                anchors.centerIn: parent
                visible: transcript.count === 0
                text: qsTr("Ask a question to start.")
                color: page.mutedColor
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            TextArea {
                id: promptField
                Layout.fillWidth: true
                Layout.preferredHeight: 84
                wrapMode: TextArea.Wrap
                placeholderText: qsTr("Ask a question")
                selectByMouse: true

                Keys.onPressed: (event) => {
                    if (event.key !== Qt.Key_Return && event.key !== Qt.Key_Enter)
                        return
                    if (event.modifiers & Qt.ShiftModifier)
                        return
                    // An input method that is still picking a candidate keeps
                    // the Enter key; sending here would cut the word in half.
                    if (promptField.preeditText && promptField.preeditText.length > 0)
                        return
                    event.accepted = true
                    page.send()
                }
            }

            Button {
                Layout.alignment: Qt.AlignBottom
                text: backend.busy ? qsTr("Stop") : qsTr("Send")
                enabled: backend.busy || promptField.text.trim().length > 0
                onClicked: page.send()
            }
        }

        // Totals across the whole chat: time, tokens and context share.
        Label {
            Layout.fillWidth: true
            visible: backend.totals.length > 0
            text: backend.totals
            color: page.mutedColor
            font.pixelSize: 12
            horizontalAlignment: Text.AlignRight
            elide: Text.ElideRight
        }
    }

    Dialog {
        id: clearDialog
        anchors.centerIn: parent
        // A width of its own: left to work one out from the label, the dialog
        // re-reads every qsTr() under it on a language change and reports a
        // binding loop on implicitWidth while it does.
        width: 320
        modal: true
        title: qsTr("New chat")
        standardButtons: Dialog.Ok | Dialog.Cancel

        Label {
            text: qsTr("Discard this conversation?")
        }

        onAccepted: {
            backend.newChat()
            promptField.clear()
            promptField.forceActiveFocus()
        }
    }
}
