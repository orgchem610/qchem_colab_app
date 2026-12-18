/*
 * 構造ビルダーのブラウザ側(gui/builder_view.py が、py3Dmolのスクリプトに追記して使う)。
 *
 * ここで行うのは、操作の受付・当たり判定(画面上の位置と原子の対応)・表示だけ。
 * 構造の変更は、操作の内容を {op: ...} の形で Colab のコールバックに渡し、Python側(builder_backend)で行う。
 * 返ってきた構造で、表示を描き直す。
 *
 * config.readOnly が真の場合は、表示専用(「① 構造ファイルと計算条件」の構造表示)。ボタンを出さず、
 * ドラッグで回転する。
 *
 * 重ねたcanvasには、原子の元素記号と、ドラッグ中の軌跡を描く。3Dmol.jsの視点はこのファイルの操作
 * (回転・拡大縮小)でしか変わらないため、視点を変えるたびに描き直す。
 */
function qchemBuilder(viewer, config) {
  'use strict';
  var DRAG_PX = 4;          // これ以上動いたらドラッグとみなす
  var CLOSE_PX = 20;        // 投げ縄の終点が始点からこの距離以内なら、閉じたとみなす
  var MIN_ATOM_PX = 9;      // 原子の当たり判定の最小半径
  var BOND_PX = 6;          // 結合の当たり判定の幅

  var state = config.state;
  // ボタンの状態は、ファイルを読み込んで表示を作り直した後も引き継ぐ
  var readOnly = !!config.readOnly;
  var saved = (!readOnly && window.qchemBuilderUi) || {};
  // 'element' | 'select' | 'bond' | 'group' | 'erase' | 'charge' | 'measure' | 'swap'
  var tool = saved.tool || 'element';
  var element = saved.element || config.defaultElement;
  var modes = Object.assign({select: 'normal', bond: 'single', group: 'benzene', erase: 'normal',
                             charge: 'plus', measure: 'normal'}, saved.modes);
  var autoHydrogen = saved.autoHydrogen === undefined ? config.autoHydrogen : saved.autoHydrogen;
  var BOND_ORDERS = {single: 1, double: 2, triple: 3};
  var selectedAtoms = [];
  var selectedBonds = [];                     // [i, j] の配列
  var picked = {group: [], others: []};       // 数値調整で選んだ原子(グループと、2〜4番目の原子)
  var measured = null;                        // 数値調整の現在の値 {kind, value}
  var swapFirst = null;                       // ラベル入替で、1番目に選んだ原子
  var pendingValue = null;                    // 応答待ちの間に動かしたスライダーの値
  var strokeId = 0;                           // スライダーを動かし始めてから離すまでを区別する番号
  var busy = false;
  var gesture = null;
  var openPopup = null;

  var host = viewer.getCanvas().parentNode;
  var width = host.clientWidth || 500;
  var height = host.clientHeight || 400;

  // ---------------------------------------------------------------- 画面の部品
  function svg(body) {
    return '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" ' +
      'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">' + body + '</svg>';
  }
  var ICONS = {
    select: {
      normal: svg('<path d="M6 3l12 10h-6l3 6.5-2.8 1.3-3-6.6L6 18z"/>'),
      lasso: svg('<ellipse cx="12" cy="9" rx="9" ry="6"/><circle cx="7" cy="15.5" r="1.8"/><path d="M7 17.5c0 2 1.5 3 3.5 3.5"/>')
    },
    bond: {
      single: svg('<path d="M4 12h16"/>'),
      double: svg('<path d="M4 9h16M4 15h16"/>'),
      triple: svg('<path d="M4 7h16M4 12h16M4 17h16"/>')
    },
    group: {
      benzene: svg('<path d="M12 3l7.8 4.5v9L12 21l-7.8-4.5v-9z"/><circle cx="12" cy="12" r="4.5"/>'),
      cyclopropane: svg('<path d="M12 4l9 15.5H3z"/>'),
      cyclobutane: svg('<path d="M5 5h14v14H5z"/>'),
      cyclopentane: svg('<path d="M12 3l9 6.5-3.4 10.5H6.4L3 9.5z"/>'),
      chair: svg('<path d="M2 16l6-7h8l6-1-6 7H8z"/>'),
      boat: svg('<path d="M2 7l5 9h10l5-9-7 4H9z"/>')
    },
    measure: {
      normal: svg('<path d="M3 18a9 9 0 0 1 18 0z"/><path d="M12 18l4.5-6M12 9v2M6.5 12l1.4 1.3"/>'),
      lasso: svg('<ellipse cx="12" cy="9" rx="9" ry="6" stroke-dasharray="0.1 3.4"/><circle cx="7" cy="15.5" r="1.8"/>' +
                 '<path d="M7 17.5c0 2 1.5 3 3.5 3.5" stroke-dasharray="0.1 3"/>')
    },
    cleanup: svg('<path d="M4 20L15 9"/><path d="M14 4v3M19 9h3M17.5 6.5l2-2M19 13l1.5 1.5"/>'),
    swap: svg('<path d="M4 8h14l-4-4M20 16H6l4 4"/>'),
    charge: {
      plus: svg('<circle cx="12" cy="12" r="8.5"/><path d="M8 12h8M12 8v8"/>'),
      minus: svg('<circle cx="12" cy="12" r="8.5"/><path d="M8 12h8"/>')
    },
    erase: {
      normal: svg('<path d="M4 15l9-10 7 7-8 9H9z"/><path d="M8.5 10l7 7"/><path d="M12 21h9"/>'),
      rect: svg('<rect x="3.5" y="5.5" width="17" height="13" stroke-dasharray="3 3"/>'),
      lasso: svg('<ellipse cx="11" cy="8.5" rx="8.5" ry="5.5" stroke-dasharray="3 3"/><path d="M11 18l5-5.5 4.5 4-4 4.5h-3z"/>')
    },
    undo: svg('<path d="M9 5L4 10l5 5"/><path d="M4 10h10.5a5 5 0 0 1 0 10H11"/>'),
    redo: svg('<path d="M15 5l5 5-5 5"/><path d="M20 10H9.5a5 5 0 0 0 0 10H13"/>')
  };
  var MODE_NAMES = {
    select: {normal: '通常選択', lasso: '投げ縄'},
    bond: {single: '単結合', double: '二重結合', triple: '三重結合'},
    group: {benzene: 'ベンゼン環', cyclopropane: 'シクロプロパン環', cyclobutane: 'シクロブタン環',
            cyclopentane: 'シクロペンタン環', chair: 'いす型シクロヘキサン環', boat: '舟型シクロヘキサン環'},
    erase: {normal: '消しゴム', rect: '長方形', lasso: '投げ縄'},
    charge: {plus: '正電荷', minus: '負電荷'},
    measure: {normal: '通常選択', lasso: '投げ縄'}
  };

  function make(tag, style, parent) {
    var node = document.createElement(tag);
    node.style.cssText = style || '';
    if (parent) { parent.appendChild(node); }
    return node;
  }
  var BUTTON_STYLE = 'min-width:36px;height:34px;padding:0 6px;margin-right:4px;border:1px solid #b8c0cc;' +
    'border-radius:4px;background:#fff;color:#222;cursor:pointer;font:bold 15px sans-serif;' +
    'display:inline-flex;align-items:center;justify-content:center;vertical-align:middle';
  function button(parent, name, title, onClick) {
    var node = make('button', BUTTON_STYLE, parent);
    node.type = 'button';
    node.title = title;
    node.setAttribute('data-name', name);
    node.addEventListener('click', onClick);
    return node;
  }

  var toolbar = make('div', 'position:relative;z-index:30;width:' + width + 'px;padding:4px 0;white-space:nowrap');
  toolbar.className = 'qchem-builder-toolbar';
  if (!readOnly) { host.parentNode.insertBefore(toolbar, host); }
  var buttons = {};
  function toolButton(name, title) {
    buttons[name] = button(toolbar, name, title, function () { chooseTool(name); });
  }
  toolButton('element', '元素(もう一度押すと周期表)');
  toolButton('select', '構造選択(もう一度押すと切り替え)');
  toolButton('bond', '結合(もう一度押すと切り替え)');
  toolButton('group', '原子団(もう一度押すと切り替え)');
  toolButton('erase', '消しゴム(もう一度押すと切り替え)');
  toolButton('charge', '電荷(もう一度押すと切り替え)');
  toolButton('measure', '数値調整(もう一度押すと切り替え)');
  buttons.cleanup = button(toolbar, 'cleanup', '結合方向整理', function () { focusView(); closePopup(); send({op: 'cleanup'}); });
  toolButton('swap', '原子ラベルスワップ');
  var TOOLS = ['element', 'select', 'bond', 'group', 'erase', 'charge', 'measure', 'swap'];
  make('span', 'display:inline-block;width:10px', toolbar);
  buttons.undo = button(toolbar, 'undo', '戻る', function () { send({op: 'undo'}); });
  buttons.redo = button(toolbar, 'redo', '進む', function () { send({op: 'redo'}); });
  buttons.undo.innerHTML = ICONS.undo;
  buttons.redo.innerHTML = ICONS.redo;
  buttons.cleanup.innerHTML = ICONS.cleanup;

  var status = make('div', 'width:' + width + 'px;min-height:16px;font:12px sans-serif;color:#b42318');
  status.className = 'qchem-builder-status';
  var info = make('div', 'width:' + width + 'px;min-height:19px;font:bold 14px sans-serif;color:#222');
  info.className = 'qchem-builder-info';
  var help = make('div', 'width:' + width + 'px;font:12px sans-serif;color:#666');
  help.textContent = (readOnly ? '回転: ドラッグ' : '回転: 右ドラッグ(またはOption/Alt+ドラッグ)') +
    ' 拡大・縮小: ホイール';

  // 数値調整の入力欄(結合長・結合角・二面角)
  var measurePanel = make('div', 'width:' + width + 'px;font:13px sans-serif;color:#222;background:#fff;display:none');
  var MEASURES = [['length', '結合長 (Å)', 0.5, 5, 0.01, 3], ['angle', '結合角 (°)', 0, 180, 0.5, 1],
                  ['dihedral', '二面角 (°)', -180, 180, 1, 1]];
  var fields = {};
  MEASURES.forEach(function (row) {
    var kind = row[0];
    var line = make('div', 'display:flex;align-items:center;gap:6px;height:28px', measurePanel);
    make('span', 'width:80px', line).textContent = row[1];
    var number = make('input', 'width:80px', line);
    var range = make('input', 'flex:1', line);
    number.type = 'number';
    range.type = 'range';
    number.setAttribute('data-name', 'number-' + kind);
    range.setAttribute('data-name', 'range-' + kind);
    [number, range].forEach(function (input) { input.min = row[2]; input.max = row[3]; input.step = row[4]; });
    number.step = 'any';
    number.addEventListener('change', function () {
      if (number.value !== '') { setGeometry(Number(number.value), null); }
    });
    range.addEventListener('input', function () {
      number.value = range.value;
      setGeometry(Number(range.value), strokeId);
    });
    range.addEventListener('change', function () { strokeId += 1; });
    fields[kind] = {number: number, range: range, digits: row[5], max: row[3]};
  });

  // ラベル入替の入力欄
  var swapPanel = make('div', 'width:' + width + 'px;font:13px sans-serif;color:#222;background:#fff;display:none;' +
                       'height:28px');
  make('span', 'margin-right:6px', swapPanel).textContent = '原子ラベル';
  var labelInput = make('input', 'width:80px', swapPanel);
  labelInput.type = 'number';
  labelInput.min = 1;
  labelInput.step = 1;
  labelInput.setAttribute('data-name', 'label');
  labelInput.addEventListener('input', function () {
    var index = Number(labelInput.value) - 1;
    swapFirst = (index >= 0 && index < state.atoms.length && index === Math.floor(index)) ? index : null;
    applyStyles();
  });

  var below = readOnly ? [help] : [info, measurePanel, swapPanel, help, status];
  below.reduce(function (previous, node) {
    host.parentNode.insertBefore(node, previous.nextSibling);
    return node;
  }, host);
  // 表示や文字の色がColabのテーマに左右されないようにする
  info.style.background = '#fff';
  help.style.background = '#fff';

  var overlay = make('canvas', 'position:absolute;left:0;top:0;z-index:10;touch-action:none;cursor:crosshair', host);
  overlay.className = 'qchem-builder-overlay';
  var ratio = window.devicePixelRatio || 1;
  if (readOnly) { overlay.style.cursor = 'grab'; }
  overlay.width = width * ratio;
  overlay.height = height * ratio;
  overlay.style.width = width + 'px';
  overlay.style.height = height + 'px';
  var ctx = overlay.getContext('2d');
  ctx.scale(ratio, ratio);
  host.tabIndex = 0;
  host.style.outline = 'none';
  host.style.border = '1px solid #ccc';
  host.style.boxSizing = 'content-box';

  function say(text) { status.textContent = text || ''; }

  function closePopup() {
    if (openPopup) { openPopup.parentNode.removeChild(openPopup); openPopup = null; }
  }

  function popup(name) {
    var node = make('div', 'position:absolute;left:0;top:42px;z-index:40;background:#fff;border:1px solid #888;' +
      'border-radius:6px;padding:6px;box-shadow:0 4px 12px rgba(0,0,0,.25)', toolbar);
    node.setAttribute('data-popup', name);
    openPopup = node;
    return node;
  }

  // キー入力(元素の指定・削除)を受け取れるように、ボタンの操作後は表示欄にフォーカスを戻す
  function focusView() { host.focus({preventScroll: true}); }

  function addHydrogenCheckbox(node) {
    var label = make('label', 'display:flex;align-items:center;gap:6px;margin-top:6px;font:13px sans-serif;' +
      'color:#222;cursor:pointer;white-space:nowrap;grid-column:1 / -1', node);
    var box = make('input', 'margin:0', label);
    box.type = 'checkbox';
    box.checked = autoHydrogen;
    box.setAttribute('data-name', 'auto-hydrogen');
    label.appendChild(document.createTextNode('自動で水素原子を追加・削除する'));
    box.addEventListener('change', function () {
      autoHydrogen = box.checked;
      remember();
    });
  }

  function showPeriodicTable() {
    var node = popup('element');
    node.style.display = 'grid';
    node.style.gridTemplateColumns = 'repeat(18, 25px)';
    node.style.gap = '1px';
    config.elements.forEach(function (symbol, index) {
      var z = index + 1, row, column;
      if (z <= 2) { row = 1; column = z === 1 ? 1 : 18; }
      else if (z <= 18) {
        row = z <= 10 ? 2 : 3;
        var offset = z - (z <= 10 ? 2 : 10);
        column = offset <= 2 ? offset : offset + 10;
      } else { row = z <= 36 ? 4 : 5; column = z - (z <= 36 ? 18 : 36); }
      var cell = button(node, 'element-' + symbol, symbol, function () { setElement(symbol); });
      cell.textContent = symbol;
      cell.style.cssText += ';min-width:25px;width:25px;height:25px;margin:0;padding:0;font-size:12px';
      cell.style.gridRow = row;
      cell.style.gridColumn = column;
      if (symbol === element) {
        cell.style.background = '#315a9e';
        cell.style.color = '#fff';
        cell.setAttribute('aria-pressed', 'true');
      }
    });
    addHydrogenCheckbox(node);
  }

  function setElement(symbol) {
    element = symbol;
    closePopup();
    refreshToolbar();
    focusView();
  }

  function showModes(name) {
    var node = popup(name);
    Object.keys(MODE_NAMES[name]).forEach(function (mode) {
      var item = button(node, name + '-' + mode, MODE_NAMES[name][mode], function () {
        modes[name] = mode;
        closePopup();
        refreshToolbar();
        focusView();
      });
      item.innerHTML = ICONS[name][mode] + '<span style="font:13px sans-serif;margin-left:8px">' +
        MODE_NAMES[name][mode] + '</span>';
      item.style.cssText += ';display:flex;justify-content:flex-start;width:220px;margin:2px 0';
      if (modes[name] === mode) { item.style.background = '#dbe7ff'; }
    });
    if (name !== 'erase') { addHydrogenCheckbox(node); }
  }

  function chooseTool(name) {
    focusView();
    if (tool === name) {
      if (openPopup) { closePopup(); }
      else if (name === 'element') { showPeriodicTable(); }
      else if (MODE_NAMES[name]) { showModes(name); }
      return;
    }
    closePopup();
    tool = name;
    clearSelection();
    say('');
    applyStyles();
    refreshToolbar();
  }

  function remember() {
    if (readOnly) { return; }
    window.qchemBuilderUi = {tool: tool, element: element, modes: modes, autoHydrogen: autoHydrogen};
  }

  function refreshToolbar() {
    remember();
    buttons.element.textContent = element;
    TOOLS.slice(1).forEach(function (name) {
      buttons[name].innerHTML = MODE_NAMES[name] ? ICONS[name][modes[name]] : ICONS[name];
    });
    TOOLS.forEach(function (name) {
      var active = tool === name;
      buttons[name].style.background = active ? '#dbe7ff' : '#fff';
      buttons[name].style.borderColor = active ? '#315a9e' : '#b8c0cc';
      buttons[name].setAttribute('aria-pressed', active ? 'true' : 'false');
    });
    ['undo', 'redo'].forEach(function (name) {
      var enabled = name === 'undo' ? state.canUndo : state.canRedo;
      buttons[name].disabled = !enabled;
      buttons[name].style.opacity = enabled ? '1' : '0.35';
    });
  }

  // ---------------------------------------------------------------- 構造の表示
  function add(a, b, s) {
    var k = s === undefined ? 1 : s;
    return {x: a.x + b.x * k, y: a.y + b.y * k, z: a.z + b.z * k};
  }
  function centroid() {
    var c = {x: 0, y: 0, z: 0};
    state.atoms.forEach(function (a) { c = add(c, a, 1 / state.atoms.length); });
    return c;
  }
  function atomSpecs() {
    var specs = state.atoms.map(function (a, i) {
      return {elem: a.elem, x: a.x, y: a.y, z: a.z, index: i, serial: i, bonds: [], bondOrder: []};
    });
    state.bonds.forEach(function (bond) {
      var i = bond[0], j = bond[1], order = bond[2];
      specs[i].bonds.push(j); specs[i].bondOrder.push(order);
      specs[j].bonds.push(i); specs[j].bondOrder.push(order);
    });
    return specs;
  }
  function setModel(specs) {
    viewer.removeAllModels();
    viewer.addModel().addAtoms(specs);
  }
  function applyStyles() {
    viewer.removeAllShapes();
    viewer.setStyle({}, config.baseStyle);
    selectedAtoms.forEach(function (i) { viewer.setStyle({index: i}, config.selectedStyle); });
    selectedBonds.forEach(function (bond) {
      var a = state.atoms[bond[0]], b = state.atoms[bond[1]];
      viewer.addCylinder({start: {x: a.x, y: a.y, z: a.z}, end: {x: b.x, y: b.y, z: b.z},
                          radius: bondOrder(bond) > 1 ? 0.34 : 0.28, color: 'orange'});
    });
    var marked = tool === 'measure' ? picked.group.concat(picked.others) : [];
    if (tool === 'swap' && swapFirst !== null) { marked = [swapFirst]; }
    marked.forEach(function (i) { viewer.setStyle({index: i}, config.selectedStyle); });
    viewer.render();
    showInfo();
    showPanels();
    redraw();
  }
  // 数値調整・ラベル入替の入力欄を、現在の選択と値に合わせる
  function showPanels() {
    measurePanel.style.display = tool === 'measure' ? 'block' : 'none';
    swapPanel.style.display = tool === 'swap' ? 'block' : 'none';
    MEASURES.forEach(function (row) {
      var field = fields[row[0]];
      var active = !!measured && measured.kind === row[0];
      field.number.disabled = !active;
      field.range.disabled = !active;
      if (!active) { field.number.value = ''; return; }
      if (pendingValue !== null) { return; }   // スライダーを動かしている途中は、上書きしない
      var value = measured.value;
      field.range.max = row[0] === 'length' ? Math.max(field.max, Math.ceil(value + 1)) : field.max;
      field.range.value = value;
      if (document.activeElement !== field.number) { field.number.value = value.toFixed(field.digits); }
    });
    if (document.activeElement !== labelInput) { labelInput.value = swapFirst === null ? '' : swapFirst + 1; }
  }
  function bondOrder(pair) {
    var found = state.bonds.filter(function (b) { return b[0] === pair[0] && b[1] === pair[1]; })[0];
    return found ? found[2] : 1;
  }
  // 構造選択で原子を1個だけ選んでいる場合に、元素記号と原子ラベル(入力ファイルでの原子の順番)を表示する
  function showInfo() {
    var index = null;
    if (tool === 'select' && selectedAtoms.length === 1 && !selectedBonds.length) { index = selectedAtoms[0]; }
    if (tool === 'swap') { index = swapFirst; }
    info.textContent = index === null ? '' :
      '元素: ' + state.atoms[index].elem + '\u3000ラベル: ' + (index + 1);
  }
  function chargeText(q) {
    if (!q) { return ''; }
    return (Math.abs(q) > 1 ? String(Math.abs(q)) : '') + (q > 0 ? '+' : '\u2212');
  }
  // 原子の球の上に元素記号(と形式電荷)を描く。手前の原子に隠れる原子の記号は描かない
  function drawLabels(atoms) {
    ctx.save();
    ctx.setLineDash([]);
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.lineJoin = 'round';
    atoms.forEach(function (a, i) {
      var hidden = atoms.some(function (b, k) {
        return k !== i && b.depth > a.depth && distance(a, b) < b.r * 0.9;
      });
      if (hidden) { return; }
      // ラベル入替では、元素記号の代わりに原子ラベル(番号)を表示する
      var text = tool === 'swap' && !readOnly ? String(i + 1) : state.atoms[i].elem + chargeText(state.atoms[i].q);
      ctx.font = 'bold ' + Math.max(9, Math.min(16, a.r * 0.95)) + 'px sans-serif';
      ctx.lineWidth = 3;
      ctx.strokeStyle = 'rgba(0,0,0,0.75)';
      ctx.strokeText(text, a.x, a.y);
      ctx.fillStyle = '#fff';
      ctx.fillText(text, a.x, a.y);
    });
    if (tool === 'measure') { drawOrder(atoms); }
    ctx.restore();
  }
  // 数値調整で選んだ順番を、原子の右上に描く
  function drawOrder(atoms) {
    var marks = picked.group.map(function (i) { return [i, 1]; })
      .concat(picked.others.map(function (i, k) { return [i, k + 2]; }));
    marks.forEach(function (mark) {
      var a = atoms[mark[0]], x = a.x + Math.max(a.r, 8) * 0.8, y = a.y - Math.max(a.r, 8) * 0.8;
      ctx.beginPath();
      ctx.arc(x, y, 8, 0, 2 * Math.PI);
      ctx.fillStyle = '#315a9e';
      ctx.fill();
      ctx.font = 'bold 11px sans-serif';
      ctx.fillStyle = '#fff';
      ctx.fillText(String(mark[1]), x, y);
    });
  }
  function rebuild() {
    setModel(atomSpecs());
    applyStyles();
  }
  // 視点を構造に合わせる。編集では、空の構造や小さい分子が大きく表示されすぎないように、
  // 中心から±4 Åの仮の原子を加えた状態で合わせてから、仮の原子を外す(表示専用では、分子に合わせる)。
  function fit() {
    var c = centroid(), specs = atomSpecs();
    (readOnly ? [] : [[4, 0], [-4, 0], [0, 3], [0, -3]]).forEach(function (d) {
      specs.push({elem: 'H', x: c.x + d[0], y: c.y + d[1], z: c.z, index: specs.length,
                  serial: specs.length, bonds: [], bondOrder: []});
    });
    setModel(specs);
    viewer.setStyle({}, config.baseStyle);
    viewer.zoomTo();
    rebuild();
  }

  // ---------------------------------------------------------------- 座標の変換
  function rotate(q, v) {
    var tx = 2 * (q[1] * v.z - q[2] * v.y);
    var ty = 2 * (q[2] * v.x - q[0] * v.z);
    var tz = 2 * (q[0] * v.y - q[1] * v.x);
    return {x: v.x + q[3] * tx + q[1] * tz - q[2] * ty,
            y: v.y + q[3] * ty + q[2] * tx - q[0] * tz,
            z: v.z + q[3] * tz + q[0] * ty - q[1] * tx};
  }
  // 画面の右向き・上向きに当たる、分子の座標系のベクトル
  function screenAxes() {
    var v = viewer.getView(), inverse = [-v[4], -v[5], -v[6], v[7]];
    return {u: rotate(inverse, {x: 1, y: 0, z: 0}), w: rotate(inverse, {x: 0, y: 1, z: 0})};
  }
  function toScreen(p) {
    var box = viewer.getCanvas().getBoundingClientRect();
    var s = viewer.modelToScreen({x: p.x, y: p.y, z: p.z});
    return {x: s.x - box.left - window.pageXOffset, y: s.y - box.top - window.pageYOffset};
  }
  // anchor を通り画面に平行な平面の上で、画面の位置 pointer に当たる点
  function planePoint(anchor, pointer) {
    var axes = screenAxes(), s0 = toScreen(anchor);
    var su = toScreen(add(anchor, axes.u)), sw = toScreen(add(anchor, axes.w));
    var a = {x: su.x - s0.x, y: su.y - s0.y}, b = {x: sw.x - s0.x, y: sw.y - s0.y};
    var det = a.x * b.y - a.y * b.x, dx = pointer.x - s0.x, dy = pointer.y - s0.y;
    var alpha = (dx * b.y - dy * b.x) / det, beta = (a.x * dy - a.y * dx) / det;
    return add(add(anchor, axes.u, alpha), axes.w, beta);
  }
  function projectAtoms() {
    var v = viewer.getView(), q = [v[4], v[5], v[6], v[7]], axes = screenAxes();
    var offset = {x: v[0], y: v[1], z: v[2]};
    return state.atoms.map(function (atom) {
      var s = toScreen(atom), s1 = toScreen(add(atom, axes.u));
      return {x: s.x, y: s.y, r: atom.r * Math.hypot(s1.x - s.x, s1.y - s.y),
              depth: rotate(q, add(atom, offset)).z};
    });
  }

  // ---------------------------------------------------------------- 当たり判定
  function distance(a, b) { return Math.hypot(a.x - b.x, a.y - b.y); }
  function hitAtom(p, atoms) {
    var best = -1;
    atoms.forEach(function (a, i) {
      if (distance(a, p) <= Math.max(a.r, MIN_ATOM_PX) && (best < 0 || a.depth > atoms[best].depth)) { best = i; }
    });
    return best;
  }
  function segmentDistance(p, a, b) {
    var dx = b.x - a.x, dy = b.y - a.y, length2 = dx * dx + dy * dy;
    var t = length2 ? Math.max(0, Math.min(1, ((p.x - a.x) * dx + (p.y - a.y) * dy) / length2)) : 0;
    return distance(p, {x: a.x + t * dx, y: a.y + t * dy});
  }
  function hitBond(p, atoms) {
    var best = null, depth = -Infinity;
    state.bonds.forEach(function (bond) {
      var a = atoms[bond[0]], b = atoms[bond[1]], mid = (a.depth + b.depth) / 2;
      var reach = BOND_PX + 2 * (bond[2] - 1);   // 多重結合は、線の幅が広い
      if (segmentDistance(p, a, b) <= reach && mid > depth) { best = [bond[0], bond[1]]; depth = mid; }
    });
    return best;
  }
  function inPolygon(p, polygon) {
    var inside = false;
    for (var i = 0, j = polygon.length - 1; i < polygon.length; j = i++) {
      var a = polygon[i], b = polygon[j];
      if ((a.y > p.y) !== (b.y > p.y) && p.x < (b.x - a.x) * (p.y - a.y) / (b.y - a.y) + a.x) { inside = !inside; }
    }
    return inside;
  }
  // 全体が領域に含まれる原子と結合を返す(結合は、原子の球の間に見えている部分で判定する)
  function inside(contains, atoms) {
    var found = {atoms: [], bonds: []};
    atoms.forEach(function (a, i) {
      var whole = [[0, 0], [a.r, 0], [-a.r, 0], [0, a.r], [0, -a.r]].every(function (d) {
        return contains({x: a.x + d[0], y: a.y + d[1]});
      });
      if (whole) { found.atoms.push(i); }
    });
    state.bonds.forEach(function (bond) {
      var a = atoms[bond[0]], b = atoms[bond[1]], length = distance(a, b);
      var from = length ? Math.min(a.r / length, 0.5) : 0.5;
      var to = length ? Math.max(1 - b.r / length, 0.5) : 0.5;
      for (var k = 0; k <= 8; k++) {
        var t = from + (to - from) * k / 8;
        if (!contains({x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t})) { return; }
      }
      found.bonds.push([bond[0], bond[1]]);
    });
    return found;
  }
  function inRectangle(start, end) {
    return function (p) {
      return p.x >= Math.min(start.x, end.x) && p.x <= Math.max(start.x, end.x) &&
             p.y >= Math.min(start.y, end.y) && p.y <= Math.max(start.y, end.y);
    };
  }
  function crossing(a, b, c, d) {
    var det = (b.x - a.x) * (d.y - c.y) - (b.y - a.y) * (d.x - c.x);
    if (!det) { return null; }
    var t = ((c.x - a.x) * (d.y - c.y) - (c.y - a.y) * (d.x - c.x)) / det;
    var s = ((c.x - a.x) * (b.y - a.y) - (c.y - a.y) * (b.x - a.x)) / det;
    return (t >= 0 && t <= 1 && s >= 0 && s <= 1) ? {x: a.x + t * (b.x - a.x), y: a.y + t * (b.y - a.y)} : null;
  }
  function area(polygon) {
    var sum = 0;
    for (var i = 0, j = polygon.length - 1; i < polygon.length; j = i++) {
      sum += (polygon[j].x + polygon[i].x) * (polygon[j].y - polygon[i].y);
    }
    return Math.abs(sum / 2);
  }
  // 投げ縄の軌跡が作る閉じた領域を返す。閉じていなければ null。
  function loopOf(path) {
    if (path.length < 4) { return null; }
    var end = path[path.length - 1];
    if (distance(end, path[0]) <= CLOSE_PX && area(path) > 200) { return path; }
    for (var j = path.length - 2; j > 1; j--) {
      for (var i = 0; i < j - 1; i++) {
        var x = crossing(path[i], path[i + 1], path[j], path[j + 1]);
        if (x) {
          var loop = [x].concat(path.slice(i + 1, j + 1));
          if (area(loop) > 400) { return loop; }
        }
      }
    }
    return null;
  }

  // ---------------------------------------------------------------- 選択と送信
  function clearSelection() {
    selectedAtoms = [];
    selectedBonds = [];
    picked = {group: [], others: []};
    measured = null;
    swapFirst = null;
    pendingValue = null;
  }
  function select(found, keep) {
    if (!keep) { clearSelection(); }
    found.atoms.forEach(function (i) {
      if (selectedAtoms.indexOf(i) < 0) { selectedAtoms.push(i); }
    });
    found.bonds.forEach(function (bond) {
      if (!selectedBonds.some(function (b) { return b[0] === bond[0] && b[1] === bond[1]; })) {
        selectedBonds.push(bond);
      }
    });
    applyStyles();
  }
  function erase(found) {
    if (found.atoms.length || found.bonds.length) {
      send({op: 'delete', atoms: found.atoms, bonds: found.bonds});
    }
  }
  function send(request) {
    if (busy) { return false; }
    if (!(window.google && google.colab && google.colab.kernel && google.colab.kernel.invokeFunction)) {
      say('Colabのカーネルと通信できません。ランタイムの接続を確認してください。');
      return false;
    }
    busy = true;
    // 消しゴムには水素のチェックボックスがないため、水素原子を自動で増減しない
    request.autoHydrogen = tool !== 'erase' && autoHydrogen;
    google.colab.kernel.invokeFunction(config.callback, [request], {}).then(function (result) {
      busy = false;
      receive(request, result.data['application/json']);
    }).catch(function (error) {
      busy = false;
      pendingValue = null;
      say('操作を反映できませんでした: ' + error);
    });
    return true;
  }
  function receive(request, next) {
    var wasEmpty = state.atoms.length === 0;
    state = next;
    if (request.op === 'measure') {          // 選び方が正しければ、選択を確定する
      if (!next.error) {
        picked = {group: request.group, others: request.others};
        measured = next.measure && next.measure.kind ? next.measure : null;
      }
      applyStyles();
    } else if (request.op === 'set_geometry') {
      if (!next.error) { measured = next.measure; }
      rebuild();
      sendPending();
    } else {
      if (request.op !== 'translate' || next.error) { clearSelection(); }
      if (wasEmpty && (request.op === 'undo' || request.op === 'redo')) { fit(); } else { rebuild(); }
    }
    refreshToolbar();
    say(next.error);
  }
  function measureRequest(group, others) { send({op: 'measure', group: group, others: others}); }
  // 数値の指定を送る。応答待ちの間は、最後の値だけを覚えておいて、後で送る
  function setGeometry(value, stroke) {
    if (!measured) { return; }
    pendingValue = {value: value, stroke: stroke};
    sendPending();
  }
  function sendPending() {
    if (busy || !pendingValue) { return; }
    var next = pendingValue;
    pendingValue = null;
    send({op: 'set_geometry', group: picked.group, others: picked.others, value: next.value,
          stroke: next.stroke === null ? null : String(next.stroke)});
  }

  // ---------------------------------------------------------------- 操作
  function pointerOf(e) {
    var box = overlay.getBoundingClientRect();
    return {x: e.clientX - box.left, y: e.clientY - box.top};
  }
  function isTranslate(g) {
    return tool === 'select' && g.atom >= 0 && selectedAtoms.indexOf(g.atom) >= 0;
  }
  function vectorFrom(from, to) { return [to.x - from.x, to.y - from.y, to.z - from.z]; }
  function asArray(p) { return [p.x, p.y, p.z]; }

  // 元素記号と、ドラッグ中の軌跡を描き直す
  function redraw(g, p) {
    ctx.clearRect(0, 0, width, height);
    drawLabels(g && g.atoms ? g.atoms : projectAtoms());
    if (!g || !g.moved) { return; }
    ctx.save();
    drawPreview(g, p);
    ctx.restore();
  }
  function isLasso() {
    return (tool === 'select' && modes.select === 'lasso') || (tool === 'erase' && modes.erase === 'lasso') ||
      (tool === 'measure' && modes.measure === 'lasso' && !picked.group.length);
  }
  function drawPreview(g, p) {
    ctx.lineWidth = 1.5;
    ctx.setLineDash([5, 4]);
    ctx.strokeStyle = '#222';
    var onEmpty = g.atom < 0 && !g.bond;
    if (isTranslate(g)) {
      ctx.strokeStyle = '#d97706';
      selectedAtoms.forEach(function (i) {
        var a = g.atoms[i];
        ctx.beginPath();
        ctx.arc(a.x + p.x - g.start.x, a.y + p.y - g.start.y, Math.max(a.r, 4), 0, 2 * Math.PI);
        ctx.stroke();
      });
    } else if (isLasso()) {
      ctx.strokeStyle = loopOf(g.path) ? '#1d5fd1' : '#111';
      ctx.beginPath();
      g.path.forEach(function (point, k) { ctx[k ? 'lineTo' : 'moveTo'](point.x, point.y); });
      ctx.stroke();
    } else if ((tool === 'select' || tool === 'group' || (tool === 'erase' && modes.erase === 'rect') ||
                (tool === 'measure' && !picked.group.length)) && onEmpty) {
      ctx.strokeRect(g.start.x, g.start.y, p.x - g.start.x, p.y - g.start.y);
    } else if (tool === 'element' || (tool === 'bond' && g.atom >= 0)) {
      var from = g.atom >= 0 ? g.atoms[g.atom] : g.start;
      ctx.beginPath();
      ctx.moveTo(from.x, from.y);
      ctx.lineTo(p.x, p.y);
      ctx.stroke();
    }
  }

  function finishElement(g, p) {
    if (!g.moved) {
      if (g.atom >= 0) {
        send({op: 'replace_element', index: g.atom, element: element});
      } else if (!g.bond) {
        var position = state.atoms.length ? asArray(planePoint(centroid(), p)) : [0, 0, 0];
        send({op: 'add_atom', element: element, position: position});
      }
      return;
    }
    var end = hitAtom(p, g.atoms);
    if (g.atom >= 0) {
      var anchor = state.atoms[g.atom];
      if (end === g.atom) { send({op: 'replace_element', index: g.atom, element: element}); }
      else if (end >= 0) { send({op: 'add_bond', first: g.atom, second: end}); }
      else {
        send({op: 'add_bonded_atom', anchor: g.atom, element: element,
              direction: vectorFrom(anchor, planePoint(anchor, p))});
      }
    } else if (end >= 0) {
      send({op: 'add_atom_bonded_at', anchor: end, element: element,
            position: asArray(planePoint(state.atoms[end], g.start))});
    }
  }

  function finishSelect(g, p) {
    var one = {atoms: g.atom >= 0 ? [g.atom] : [], bonds: (g.atom < 0 && g.bond) ? [g.bond] : []};
    if (!g.moved) {
      select(one, g.shift);
    } else if (isTranslate(g)) {
      var grabbed = state.atoms[g.atom];
      var target = planePoint(grabbed, {x: g.atoms[g.atom].x + p.x - g.start.x,
                                        y: g.atoms[g.atom].y + p.y - g.start.y});
      send({op: 'translate', atoms: selectedAtoms.slice(), vector: vectorFrom(grabbed, target)});
    } else if (modes.select === 'lasso') {
      var loop = loopOf(g.path);
      if (loop) { select(inside(function (q) { return inPolygon(q, loop); }, g.atoms), g.shift); }
    } else if (g.atom < 0 && !g.bond) {
      select(inside(inRectangle(g.start, p), g.atoms), g.shift);
    }
  }

  function finishErase(g, p) {
    if (modes.erase === 'normal') {
      if (!g.moved) {
        erase({atoms: g.atom >= 0 ? [g.atom] : [], bonds: (g.atom < 0 && g.bond) ? [g.bond] : []});
      }
    } else if (g.moved && modes.erase === 'rect') {
      if (g.atom < 0 && !g.bond) { erase(inside(inRectangle(g.start, p), g.atoms)); }
    } else if (g.moved) {
      var loop = loopOf(g.path);
      if (loop) { erase(inside(function (q) { return inPolygon(q, loop); }, g.atoms)); }
    }
  }

  function finishBond(g, p) {
    var order = BOND_ORDERS[modes.bond];
    if (!g.moved) {
      if (g.atom < 0 && g.bond) { send({op: 'set_bond', first: g.bond[0], second: g.bond[1], order: order}); }
      return;
    }
    var end = hitAtom(p, g.atoms);
    if (g.atom >= 0 && end >= 0 && end !== g.atom) {
      send({op: 'set_bond', first: g.atom, second: end, order: order});
    }
  }

  function finishCharge(g) {
    if (!g.moved && g.atom >= 0) {
      send({op: 'change_charge', index: g.atom, delta: modes.charge === 'plus' ? 1 : -1});
    }
  }

  function finishGroup(g, p) {
    var ring = modes.group;
    if (g.moved) {   // 何もない場所からのドラッグで、複数の結合を囲む
      if (g.atom < 0 && !g.bond) {
        var bonds = inside(inRectangle(g.start, p), g.atoms).bonds;
        if (bonds.length) { send({op: 'fuse_ring', ring: ring, bonds: bonds}); }
      }
    } else if (g.atom >= 0) {
      send({op: 'attach_ring', ring: ring, atom: g.atom});
    } else if (g.bond) {
      send({op: 'fuse_ring', ring: ring, bonds: [g.bond]});
    } else {
      var axes = screenAxes();
      var position = state.atoms.length ? asArray(planePoint(centroid(), p)) : [0, 0, 0];
      send({op: 'add_ring', ring: ring, position: position, axes: [asArray(axes.u), asArray(axes.w)]});
    }
  }

  function finishMeasure(g, p) {
    if (!g.moved) {
      if (g.atom < 0) { clearSelection(); applyStyles(); return; }
      if (picked.group.indexOf(g.atom) >= 0 || picked.others.indexOf(g.atom) >= 0) { return; }
      if (!picked.group.length) { measureRequest([g.atom], []); }
      else if (picked.others.length < 3) { measureRequest(picked.group, picked.others.concat([g.atom])); }
      return;
    }
    if (picked.group.length) { return; }
    var contains = null;
    if (modes.measure === 'lasso') {
      var loop = loopOf(g.path);
      if (loop) { contains = function (q) { return inPolygon(q, loop); }; }
    } else if (g.atom < 0 && !g.bond) {
      contains = inRectangle(g.start, p);
    }
    if (contains) {
      var atoms = inside(contains, g.atoms).atoms;
      if (atoms.length) { measureRequest(atoms, []); }
    }
  }

  function finishSwap(g) {
    if (g.moved) { return; }
    if (g.atom < 0 || g.atom === swapFirst) { swapFirst = null; }
    else if (swapFirst === null) { swapFirst = g.atom; }
    else { send({op: 'swap_labels', first: swapFirst, second: g.atom}); return; }
    applyStyles();
  }

  function turn(dx, dy) {
    var v = viewer.getView();
    var multiply = function (a, b) {
      return [a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1],
              a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0],
              a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3],
              a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2]];
    };
    var aroundY = [0, Math.sin(dx * 0.005), 0, Math.cos(dx * 0.005)];
    var aroundX = [Math.sin(dy * 0.005), 0, 0, Math.cos(dy * 0.005)];
    var q = multiply(multiply(aroundX, aroundY), [v[4], v[5], v[6], v[7]]);
    viewer.setView([v[0], v[1], v[2], v[3], q[0], q[1], q[2], q[3]]);
    viewer.render();
    redraw();
  }

  overlay.addEventListener('pointerdown', function (e) {
    e.preventDefault();
    closePopup();
    host.focus({preventScroll: true});
    var p = pointerOf(e);
    if (e.button === 2 || (e.button === 0 && (e.altKey || readOnly))) {
      gesture = {rotate: true, last: p};
    } else if (e.button === 0 && !busy) {
      var atoms = projectAtoms();
      gesture = {start: p, path: [p], atoms: atoms, atom: hitAtom(p, atoms), bond: null,
                 moved: false, shift: e.shiftKey};
      if (gesture.atom < 0) { gesture.bond = hitBond(p, atoms); }
    } else {
      return;
    }
    overlay.setPointerCapture(e.pointerId);
  });
  overlay.addEventListener('pointermove', function (e) {
    if (!gesture) { return; }
    var p = pointerOf(e);
    if (gesture.rotate) {
      turn(p.x - gesture.last.x, p.y - gesture.last.y);
      gesture.last = p;
      return;
    }
    if (distance(p, gesture.start) > DRAG_PX) { gesture.moved = true; }
    if (distance(p, gesture.path[gesture.path.length - 1]) > 3) { gesture.path.push(p); }
    redraw(gesture, p);
  });
  overlay.addEventListener('pointerup', function (e) {
    var g = gesture;
    gesture = null;
    redraw();
    if (!g || g.rotate) { return; }
    var p = pointerOf(e);
    if (distance(p, g.path[g.path.length - 1]) > 0) { g.path.push(p); }
    if (tool === 'element') { finishElement(g, p); }
    else if (tool === 'select') { finishSelect(g, p); }
    else if (tool === 'bond') { finishBond(g, p); }
    else if (tool === 'group') { finishGroup(g, p); }
    else if (tool === 'charge') { finishCharge(g); }
    else if (tool === 'measure') { finishMeasure(g, p); }
    else if (tool === 'swap') { finishSwap(g); }
    else { finishErase(g, p); }
  });
  overlay.addEventListener('pointercancel', function () {
    gesture = null;
    redraw();
  });
  overlay.addEventListener('contextmenu', function (e) { e.preventDefault(); });
  overlay.addEventListener('wheel', function (e) {
    e.preventDefault();
    viewer.zoom(Math.exp(-e.deltaY * 0.0015));   // トラックパッドの細かい移動量にも比例させる
    redraw();
  }, {passive: false});
  function onKey(e) {
    if (e.key === 'Escape') { closePopup(); return; }
    if (e.target.tagName === 'INPUT') { return; }
    if ((e.key === 'Backspace' || e.key === 'Delete') && tool === 'select') {
      e.preventDefault();
      erase({atoms: selectedAtoms.slice(), bonds: selectedBonds.slice()});
      return;
    }
    // 元素ボタンの選択中は、1文字の元素記号(H・B・C・N・O・F・P・S・K・V・Y・I)をキーで指定できる
    if (tool === 'element' && !e.ctrlKey && !e.metaKey && !e.altKey && e.key.length === 1) {
      var symbol = e.key.toUpperCase();
      if (config.elements.indexOf(symbol) >= 0) {
        e.preventDefault();
        setElement(symbol);
      }
    }
  }
  if (!readOnly) { host.parentNode.addEventListener('keydown', onKey); }

  refreshToolbar();
  fit();
  // 表示欄の大きさが決まった後に、元素記号の位置を合わせ直す
  window.requestAnimationFrame(function () { redraw(); });
}
