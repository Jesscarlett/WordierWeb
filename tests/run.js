// Run every Learn JavaScript test with: node tests/run.js
// Uses Node's built-in modules; npm installation is not required.
const fs = require('fs');
const path = require('path');
const {spawnSync} = require('child_process');

const directory = path.join(__dirname, 'learn');
const files = fs.readdirSync(directory).filter(name => /^test_.*\.js$/.test(name)).sort();
if (!files.length) {
    console.error('No Learn JavaScript tests were found.');
    process.exitCode = 1;
} else {
    let failures = 0;
    for (const file of files) {
        const result = spawnSync(process.execPath, [path.join(directory, file)], {encoding: 'utf8'});
        if (result.status === 0) {
            console.log('PASS ' + file);
        } else {
            failures++;
            console.error('FAIL ' + file);
            if (result.error) console.error(result.error.message);
            if (result.stdout) process.stderr.write(result.stdout);
            if (result.stderr) process.stderr.write(result.stderr);
        }
    }
    console.log(`${files.length - failures}/${files.length} JavaScript test files passed.`);
    process.exitCode = failures ? 1 : 0;
}
