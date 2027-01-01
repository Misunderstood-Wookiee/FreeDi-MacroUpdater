// Copyright (C) 2026 Jürgen Herrmann
// SPDX-License-Identifier: GPL-2.0-only

// Loads web/app.js with a minimal stand-in for the DOM, renders one scan result and clicks
// its checkboxes. Prints what "Apply" would send after each step. Used by test_web_app.py.

'use strict';

const fs = require('fs');
const path = require('path');
const vm = require('vm');

class FakeElement {
  constructor() {
    this.children = [];
    this.listeners = {};
    this.className = '';
    this.textContent = '';
    this.style = {};
    this.dataset = {};
    this.classList = { add() {}, remove() {}, toggle() {}, contains: () => true };
  }
  appendChild(child) {
    this.children.push(child);
    return child;
  }
  removeChild(child) {
    this.children = this.children.filter((item) => item !== child);
  }
  get firstChild() {
    return this.children[0] || null;
  }
  set innerHTML(_value) {
    this.children = [];
  }
  addEventListener(type, listener) {
    (this.listeners[type] = this.listeners[type] || []).push(listener);
  }
  setAttribute() {}
  removeAttribute() {}
  getAttribute() {
    return null;
  }
  querySelector() {
    return new FakeElement();
  }
}

const byId = new Map();
const document = {
  body: new FakeElement(),
  createElement: () => new FakeElement(),
  createTextNode: () => new FakeElement(),
  getElementById: (id) => {
    if (!byId.has(id)) {
      byId.set(id, new FakeElement());
    }
    return byId.get(id);
  },
  getElementsByTagName: () => [],
  addEventListener() {},
};
const i18n = {
  t: (key) => key,
  init: () => new Promise(() => {}), // the page's start-up requests never run
};
const window = { location: { pathname: '/', href: 'http://localhost/' }, URL, i18n };

const context = vm.createContext({ document, window, i18n, console });
const source = fs.readFileSync(path.join(__dirname, '..', 'web', 'app.js'), 'utf8');
vm.runInContext(source, context);

function checkboxes(node) {
  const own = node.type === 'checkbox' ? [node] : [];
  return own.concat(...node.children.map(checkboxes));
}

function texts(node) {
  return [node.textContent].concat(...node.children.map(texts)).filter(Boolean);
}

function exerciseMerge() {
  vm.runInContext(
    `renderScanResults({ scanId: 'merge-scan', additions: [], warnings: [], modified: [
       { name: 'mergeable', version: '2', local_modified: true,
         merge_preview: '# my note\\n[gcode_macro mergeable]\\n', merge_diff: '+new' },
     ] })`,
    context
  );
  const [mergeable] = document.getElementById('modified').children;
  const [mergeReplace, mergeKeep, mergeOption] = checkboxes(mergeable);
  const mergeState = () => ({
    updates: Object.fromEntries(
      vm.runInContext('getSelectedUpdates()', context).map((item) => [item.name, item.action])
    ),
    count: document.getElementById('selected-count').textContent,
    checked: checkboxes(mergeable).map((box) => Boolean(box.checked)),
  });
  const result = { mergeInitial: mergeState(), mergeTexts: texts(mergeable) };
  click(mergeOption);
  result.mergeSelected = mergeState();
  click(mergeKeep);
  result.keepAfterMerge = mergeState();
  click(mergeOption);
  result.mergeAfterKeep = mergeState();
  click(mergeReplace);
  result.replaceAfterMerge = mergeState();
  click(mergeOption);
  click(mergeOption);
  result.mergeDeselected = mergeState();
  return result;
}

const mergeResult = exerciseMerge();

function click(box) {
  box.checked = !box.checked;
  for (const listener of box.listeners.change || []) {
    listener();
  }
}

vm.runInContext(
  `renderScanResults({ scanId: 's', additions: [{ name: 'fresh', version: '2' }], warnings: [], modified: [
     { name: 'official', version: '2', diff: '' },
     { name: 'own', version: '2', diff: '', local_modified: true },
   ] })`,
  context
);

const [official, own] = context.document.getElementById('modified').children;
const [fresh] = context.document.getElementById('new').children;
const state = () => ({
  updates: Object.fromEntries(
    vm.runInContext('getSelectedUpdates()', context).map((item) => [item.name, item.action])
  ),
  count: document.getElementById('selected-count').textContent,
  checked: checkboxes(own).map((box) => Boolean(box.checked)),
});

const result = {
  ...mergeResult,
  officialTexts: texts(official),
  ownTexts: texts(own),
  freshTexts: texts(fresh),
  initialOfficialChecked: checkboxes(official)[0].checked,
  initial: state(),
};

const [replace, keep] = checkboxes(own);
click(replace);
result.replaceTicked = state();
click(replace);
result.replaceUnticked = state();
if (keep) {
  click(keep);
  result.keepTicked = state();
  click(replace);
  result.replaceAfterKeep = state();
  click(keep);
  result.keepAfterReplace = state();
  click(keep);
  result.keepUnticked = state();
}
click(checkboxes(official)[0]);
result.officialUnticked = state();
click(checkboxes(fresh)[0]);
result.freshUnticked = state();

process.stdout.write(JSON.stringify(result));
