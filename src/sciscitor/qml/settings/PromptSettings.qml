import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts


// The Prompts page of the settings window: every prompt in the list on the
// left, the fields of the selected one on the right. A prompt that came with
// the program is shown but cannot be changed, so the fields turn read-only and
// Duplicate is the way to make an editable copy. The draft lives here, so
// nothing reaches the backend until the window calls apply() from its OK.
Item {
    id: page

    // Row of the list the form is editing.
    property int selected: 0

    // Whether that row came with the program; its text is not ours to change.
    property bool editingBuiltin: false

    // What the backend answered when the last save was tried, or why the data
    // file could not be opened at all.
    property string error: ""

    // Fill the draft from the backend; the window calls this on open with the
    // row its entry point leads to, or with -1 for the first one.
    function load(row) {
        draft.clear()
        const prompts = backend.prompts
        for (let i = 0; i < prompts.length; ++i)
            draft.append(copyOf(prompts[i]))
        // A file that could not be opened leaves only the built-in prompts
        // here, which would look like the reader's own went missing.
        page.error = backend.dataError
        page.selected = Math.max(0, Math.min(row, draft.count - 1))
        page.showPrompt(page.selected)
    }

    // Write the draft back; false tells the window to stay open.
    function apply() {
        const prompts = []
        for (let i = 0; i < draft.count; ++i) {
            const prompt = draft.get(i)
            // Built-in rows are shown, never written back: they are constants
            // of the program rather than part of the file.
            if (prompt.builtin === true)
                continue
            prompts.push({ name: prompt.name, instructions: prompt.instructions })
        }
        page.error = backend.savePrompts(prompts)
        return page.error === ""
    }

    function copyOf(prompt) {
        return {
            name: prompt.name,
            instructions: prompt.instructions,
            builtin: prompt.builtin === true
        }
    }

    function showPrompt(index) {
        if (index < 0 || index >= draft.count)
            return
        // The list highlights the row the form is editing, even after a
        // removal moved the remaining rows up.
        promptList.currentIndex = index
        const prompt = draft.get(index)
        page.editingBuiltin = prompt.builtin === true
        nameField.text = prompt.name
        bodyField.text = prompt.instructions
    }

    function taken(name) {
        for (let i = 0; i < draft.count; ++i) {
            if (draft.get(i).name === name)
                return true
        }
        return false
    }

    function uniqueName(base) {
        let name = base
        let number = 2
        while (taken(name))
            name = base + " " + number++
        return name
    }

    function add(fields) {
        const prompt = copyOf(fields)
        prompt.builtin = false
        prompt.name = uniqueName(prompt.name)
        draft.append(prompt)
        page.selected = draft.count - 1
        page.showPrompt(page.selected)
        page.error = ""
    }

    ListModel {
        id: draft
    }

    onSelectedChanged: page.showPrompt(page.selected)

    RowLayout {
        anchors.fill: parent
        spacing: 16

        // Capped as well as preferred: the list inside fills its width, which
        // otherwise leaves this column without an upper bound beside the form.
        ColumnLayout {
            Layout.preferredWidth: 180
            Layout.maximumWidth: 180
            Layout.fillHeight: true
            spacing: 8

            ListView {
                id: promptList
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                model: draft
                currentIndex: page.selected
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar {}

                delegate: ItemDelegate {
                    required property string name
                    required property bool builtin
                    // Declaring required properties turns the implicit roles off,
                    // so the row number has to be asked for as well.
                    required property int index

                    width: ListView.view.width
                    text: builtin ? qsTr("%1 (built-in)").arg(name) : name
                    highlighted: ListView.isCurrentItem
                    onClicked: {
                        page.selected = index
                        page.error = ""
                    }
                }
            }

            Button {
                Layout.fillWidth: true
                text: qsTr("Add")
                onClicked: page.add(backend.promptTemplate)
            }

            Button {
                Layout.fillWidth: true
                text: qsTr("Duplicate")
                enabled: draft.count > 0
                onClicked: page.add(draft.get(page.selected))
            }

            Button {
                Layout.fillWidth: true
                text: qsTr("Remove")
                // The prompts that came with the program always stay.
                enabled: draft.count > 0 && !page.editingBuiltin
                onClicked: {
                    draft.remove(page.selected)
                    page.selected = Math.min(page.selected, draft.count - 1)
                    page.showPrompt(page.selected)
                    page.error = ""
                }
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 8

            GridLayout {
                Layout.fillWidth: true
                columns: 2
                columnSpacing: 12

                Label {
                    text: qsTr("Name")
                }

                TextField {
                    id: nameField
                    Layout.fillWidth: true
                    readOnly: page.editingBuiltin
                    placeholderText: qsTr("Name of this prompt")
                    onTextEdited: draft.setProperty(page.selected, "name", text)
                }
            }

            Label {
                text: qsTr("Instructions")
            }

            TextArea {
                id: bodyField
                Layout.fillWidth: true
                Layout.fillHeight: true
                readOnly: page.editingBuiltin
                wrapMode: TextArea.Wrap
                selectByMouse: true
                placeholderText: qsTr("What the model should do with the pasted text")
                onTextEdited: draft.setProperty(page.selected, "instructions", text)
            }

            Label {
                Layout.fillWidth: true
                visible: page.editingBuiltin
                text: qsTr("This prompt came with the program, so it cannot be changed "
                           + "and is updated with each version.")
                      + " "
                      + qsTr("Use Duplicate to start your own copy.")
                color: palette.mid
                font.pixelSize: 12
                wrapMode: Text.Wrap
            }

            Label {
                Layout.fillWidth: true
                visible: page.error.length > 0
                text: page.error
                color: "#b3261e"
                font.pixelSize: 12
                wrapMode: Text.Wrap
            }
        }
    }
}
