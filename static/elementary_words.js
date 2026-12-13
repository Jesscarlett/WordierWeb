const elementaryWords = JSON.parse(
    document.getElementById('elementary-words-data').textContent
);
const elementaryModuleSize = 25;
let elementaryWordIndex = elementaryWords.findIndex(
    entry => entry.word === document.getElementById('fh_word').textContent.trim()
);

function renderElementaryWord(index) {
    elementaryWordIndex = (index + elementaryWords.length) % elementaryWords.length;
    const entry = elementaryWords[elementaryWordIndex];
    const moduleNumber = Math.floor(elementaryWordIndex / elementaryModuleSize) + 1;

    document.querySelector('#fh_module strong').textContent =
        'Module ' + moduleNumber + ' - Word ' + entry.id;
    document.getElementById('fh_word').textContent = entry.word;
    document.getElementById('fh_sentence').textContent = '';
    document.getElementById('fh_sentence').hidden = true;
}

function show_module(selectedModule) {
    const moduleNumber = Number(selectedModule);
    const index = (moduleNumber - 1) * elementaryModuleSize;
    if (Number.isInteger(moduleNumber) && index >= 0 && index < elementaryWords.length) {
        renderElementaryWord(index);
    }
}

function last_word() {
    renderElementaryWord(elementaryWordIndex - 1);
}

function next_word() {
    renderElementaryWord(elementaryWordIndex + 1);
}

function show_sentence() {
    document.getElementById('fh_sentence').textContent =
        elementaryWords[elementaryWordIndex].sentence;
    document.getElementById('fh_sentence').hidden = false;
}
