const fs = require('fs');
const filepath = 'D:\\gitwork\\xianyu-bridge-v2\\static\\index.html';
let lines = fs.readFileSync(filepath, 'utf8').split('\n');

// Find AI Settings page block
let aiStart = -1, aiEnd = -1;
for (let i = 0; i < lines.length; i++) {
    if (lines[i].includes('<!-- AI Settings Page -->')) aiStart = i;
    if (aiStart !== -1 && aiEnd === -1 && lines[i].trim() === '</div>' && i > aiStart + 5) {
        // Find the closing </div> of the AI settings page
        // Count depth
        let depth = 0;
        for (let j = aiStart; j < lines.length; j++) {
            const opens = (lines[j].match(/<div/g) || []).length;
            const closes = (lines[j].match(/<\/div>/g) || []).length;
            depth += opens - closes;
            if (depth <= 0 && j > aiStart) { aiEnd = j + 1; break; }
        }
        break;
    }
}
if (aiEnd === -1) {
    // fallback: find empty line after AI page
    for (let i = aiStart + 3; i < lines.length; i++) {
        if (lines[i].trim() === '' && lines[i+1] && lines[i+1].includes('<!-- Scan Login')) {
            aiEnd = i;
            break;
        }
    }
}

console.log(`AI block: ${aiStart+1} to ${aiEnd}`);

const aiBlock = lines.slice(aiStart, aiEnd);
console.log(`Block size: ${aiBlock.length} lines`);

// Remove from current position
lines.splice(aiStart, aiEnd - aiStart);

// Now find the correct insert position: after page-events close, before main content close
// After removal, find page-events
let eventsEnd = -1;
for (let i = lines.length - 1; i >= 0; i--) {
    if (lines[i].includes('id="page-events"')) {
        // Find its closing div - scan forward counting depth
        let depth = 0;
        for (let j = i; j < lines.length; j++) {
            depth += (lines[j].match(/<div/g) || []).length;
            depth -= (lines[j].match(/<\/div>/g) || []).length;
            if (depth <= 0 && j > i) {
                eventsEnd = j;
                break;
            }
        }
        break;
    }
}

console.log(`page-events ends at line ${eventsEnd + 1}`);
console.log(`Line at eventsEnd: "${lines[eventsEnd]?.trim()}"`);
console.log(`Line after: "${lines[eventsEnd+1]?.trim()}"`);
console.log(`Line +2: "${lines[eventsEnd+2]?.trim()}"`);

// Insert after eventsEnd, before main content close
// Need to add proper indentation (12 spaces for page content inside main area)
const indentedBlock = aiBlock.map(line => {
    // Current indentation is 4 spaces, needs to be 12
    if (line.trim() === '') return line;
    // Add 8 spaces to shift from layout level to main content level
    return '        ' + line;
});

lines.splice(eventsEnd + 1, 0, '', ...indentedBlock);

fs.writeFileSync(filepath, lines.join('\n'), 'utf8');
console.log('Fixed! AI Settings page now inside main content area');
