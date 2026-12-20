/*
 * 構造ビルダーのブラウザ側(gui/builder_view.py が、py3Dmolのスクリプトに追記して使う)。
 *
 * ここで行うのは、操作の受付・当たり判定(画面上の位置と原子の対応)・表示だけ。
 * 構造の変更は、操作の内容を {op: ...} の形で Colab のコールバックに渡し、Python側(builder_backend)で行う。
 * 返ってきた構造で、表示を描き直す。
 *
 * config.readOnly が真の場合は、表示専用(「① 構造ファイルと計算条件」「③ 可視化」の構造表示)。ボタンを出さず、
 * ドラッグで回転する。原子は、Shift/Ctrl/Command+クリックで複数選択できる。
 *
 * 原子を2〜4個選ぶと(構造選択と表示専用)、結合長・結合角・二面角を、元素と原子ラベルを表示する欄に表示する。
 * 数値の計算は、Python側(config.callback の {op: 'measure_selection', indices: [...]})で行う。
 * 構造選択では、原子を1個ずつ選んだ場合だけ表示する(長方形・投げ縄で複数の原子を一度に選ぶと、選んだ順が決まらないため)。
 *
 * 視点の操作: Option/Alt+ドラッグで回転、右ドラッグ・Shift+ドラッグで平行移動、ホイールで拡大・縮小。
 * 結合(原子も結合もない場所から)・消しゴム(消しゴム)・電荷・数値調整(通常)・ラベルスワップ・構造選択(通常選択)では、
 * ふつうのドラッグでも回転する(構造選択で選択中の原子からのドラッグは、その原子の平行移動)。
 * 構造選択の長方形選択・投げ縄選択では、Ctrl/Command+ドラッグで追加選択する。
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
                             charge: 'plus', measure: 'normal', swap: 'exchange'}, saved.modes);
  // 元素記号の表示は、ビルダーと「①」の表示専用で、別々に覚える
  var savedPreview = (readOnly && window.qchemPreviewUi) || {};
  var showSymbols = readOnly ? savedPreview.showSymbols !== false :
    (saved.showSymbols === undefined ? config.showSymbols !== false : saved.showSymbols);
  var autoHydrogen = saved.autoHydrogen === undefined ? config.autoHydrogen : saved.autoHydrogen;
  var BOND_ORDERS = {single: 1, double: 2, triple: 3};
  // 数値入力や表で指示した原子の強調表示(選択の橙色と区別する)
  var highlightStyle = JSON.parse(JSON.stringify(config.selectedStyle));
  Object.keys(highlightStyle).forEach(function (key) { highlightStyle[key].color = '#2bb5ff'; });
  var selectedAtoms = [];
  var selectedBonds = [];                     // [i, j] の配列
  var orderKnown = true;                      // 選択した原子の順番が決まっているか(複数の原子を一度に選ぶと false)
  var selectionMeasure = null;                // 選択した原子の {key, kind, value, error}(Pythonからの応答)
  var measureSeq = 0;                         // 問い合わせの番号(古い応答を捨てるため)
  var picked = {group: [], others: []};       // 数値調整で選んだ原子(グループと、2〜4番目の原子)
  var measured = null;                        // 数値調整の現在の値 {kind, value}
  var swapFirst = null;                       // ラベル入替(交換)で、1番目に選んだ原子
  var highlighted = [];                       // 数値入力や表で指示した原子(選択とは別に強調する)
  var pendingValue = null;                    // 応答待ちの間に動かしたスライダーの値
  var strokeId = 0;                           // スライダーを動かし始めてから離すまでを区別する番号
  var busy = false;
  var gesture = null;
  var openPopup = null;

  var host = viewer.getCanvas().parentNode;
  var width = host.clientWidth || 500;
  var height = host.clientHeight || 400;
  var root = host.parentNode;
  var row = host;
  if (!readOnly) {   // 構造表示領域の右隣に、ラベル一括変更の表を置く
    row = make('div', 'display:flex;align-items:flex-start;gap:10px');
    root.insertBefore(row, host);
    row.appendChild(host);
    host.style.flex = 'none';   // 出力欄が狭くても、表示欄を縮めない
  }

  // ---------------------------------------------------------------- 画面の部品
  function svg(body) {
    return '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" ' +
      'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">' + body + '</svg>';
  }
  var ICONS = {
    select: {
      normal: svg('<path d="M6 3l12 10h-6l3 6.5-2.8 1.3-3-6.6L6 18z"/>'),
      rect: svg('<rect x="3.5" y="5.5" width="17" height="13"/>'),
      lasso: svg('<ellipse cx="12" cy="9" rx="9" ry="6"/><circle cx="7" cy="15.5" r="1.8"/><path d="M7 17.5c0 2 1.5 3 3.5 3.5"/>')
    },
    bond: {
      single: svg('<path d="M4 12h16"/>'),
      double: svg('<path d="M4 9h16M4 15h16"/>'),
      triple: svg('<path d="M4 7h16M4 12h16M4 17h16"/>'),
      delete: svg('<path d="M3 12h18" stroke-dasharray="3 3"/><path d="M9 7l6 10M15 7l-6 10"/>')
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
    swap: {
      exchange: svg('<path d="M4 8h14l-4-4M20 16H6l4 4"/>'),
      batch: svg('<path d="M10 6h10M10 12h10M10 18h10"/><circle cx="5" cy="6" r="1"/><circle cx="5" cy="12" r="1"/><circle cx="5" cy="18" r="1"/>')
    },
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
    select: {normal: '通常選択', rect: '長方形選択', lasso: '投げ縄選択'},
    bond: {single: '単結合', double: '二重結合', triple: '三重結合', delete: '結合削除'},
    group: {benzene: 'ベンゼン', cyclopropane: 'シクロプロパン', cyclobutane: 'シクロブタン',
            cyclopentane: 'シクロペンタン', chair: 'いす型シクロヘキサン', boat: '舟型シクロヘキサン'},
    erase: {normal: '消しゴム', rect: '長方形削除', lasso: '投げ縄削除'},
    charge: {plus: '正電荷', minus: '負電荷'},
    measure: {normal: '通常', lasso: '投げ縄'},
    swap: {exchange: '交換', batch: '一括変更'}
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
  // 選択中のボタンとモードの機能名と説明(1行。内容は config.descriptions で変える)
  var describe = make('div', 'width:' + width + 'px;height:20px;line-height:20px;font:13px sans-serif;color:#333;' +
                      'background:#fff;white-space:nowrap;overflow:hidden;text-overflow:ellipsis');
  describe.className = 'qchem-builder-description';
  if (!readOnly) {
    root.insertBefore(describe, row);
    root.insertBefore(toolbar, row);
  }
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
  toolButton('swap', '原子ラベルスワップ(もう一度押すと切り替え)');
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
  help.textContent = (readOnly ? '回転: ドラッグ' : '回転: Option/Alt+ドラッグ') +
    ', 平行移動: 右ドラッグ・Shift+ドラッグ, 拡大・縮小: ホイール' +
    (readOnly ? ', 原子を複数選択: Shift/Ctrl/Command+クリック' : '');

  // 元素記号の表示の切り替え
  var options = make('div', 'width:' + width + 'px;font:13px sans-serif;color:#222;background:#fff;margin-top:4px');
  var symbolLabel = make('label', 'display:inline-flex;align-items:center;gap:6px;cursor:pointer', options);
  var symbolBox = make('input', 'margin:0', symbolLabel);
  symbolBox.type = 'checkbox';
  symbolBox.checked = showSymbols;
  symbolBox.setAttribute('data-name', 'show-symbols');
  symbolLabel.appendChild(document.createTextNode('元素記号を表示する'));
  symbolBox.addEventListener('change', function () {
    showSymbols = symbolBox.checked;
    remember();
    redraw();
  });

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
  // 入力した番号の原子は、強調表示するだけ(選択は、原子をクリックして行う)
  labelInput.addEventListener('input', function () {
    var index = Number(labelInput.value) - 1;
    var valid = labelInput.value !== '' && index >= 0 && index < state.atoms.length && index === Math.floor(index);
    highlighted = valid ? [index] : [];
    applyStyles();
  });

  // ラベルの一括変更の表(元素記号・現在のラベル・変更後のラベル)
  var batchPanel = make('div', 'flex:none;width:330px;height:' + (height + 2) + 'px;display:none;flex-direction:column;' +
    'border:1px solid #ccc;box-sizing:border-box;font:13px sans-serif;color:#222;background:#fff', row);
  var scroller = make('div', 'flex:1;overflow:auto', batchPanel);
  var table = make('table', 'width:100%;border-collapse:collapse', scroller);
  var head = make('tr', '', make('thead', '', table));
  ['元素記号', '現在のラベル', '変更後のラベル'].forEach(function (title) {
    make('th', 'position:sticky;top:0;background:#eef1f6;border:1px solid #ccc;padding:3px 6px;font-weight:bold;' +
      'font-size:12px;white-space:nowrap', head)
      .textContent = title;
  });
  var tableBody = make('tbody', '', table);
  var footer = make('div', 'padding:6px;border-top:1px solid #ccc', batchPanel);
  var updateButton = make('button', 'height:28px;padding:0 10px;cursor:pointer', footer);
  updateButton.type = 'button';
  updateButton.textContent = '原子ラベルを更新する';
  updateButton.setAttribute('data-name', 'update-labels');
  var failure = make('span', 'margin-left:8px;color:#b42318;font-weight:bold', footer);
  failure.setAttribute('data-name', 'update-failure');
  var tableRows = [];

  var below = readOnly ? [options, info, help] : [options, info, measurePanel, swapPanel, help, status];
  below.reduce(function (previous, node) {
    root.insertBefore(node, previous.nextSibling);
    return node;
  }, row);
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
  var toast = make('div', 'position:absolute;top:8px;left:50%;transform:translateX(-50%);z-index:25;' +
    'padding:6px 14px;background:rgba(30,30,30,0.85);color:#fff;font:bold 13px sans-serif;border-radius:4px;' +
    'display:none;pointer-events:none', host);
  toast.className = 'qchem-builder-toast';
  var toastTimer = null;
  function showToast(text) {
    toast.textContent = text;
    toast.style.display = 'block';
    window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(function () { toast.style.display = 'none'; }, 2000);
  }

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
        clearSelection();
        buildTable();
        applyStyles();
        refreshToolbar();
        focusView();
      });
      item.innerHTML = ICONS[name][mode] + '<span style="font:13px sans-serif;margin-left:8px">' +
        MODE_NAMES[name][mode] + '</span>';
      item.style.cssText += ';display:flex;justify-content:flex-start;width:220px;margin:2px 0';
      if (modes[name] === mode) { item.style.background = '#dbe7ff'; }
    });
    if (name !== 'erase' && name !== 'measure' && name !== 'swap') { addHydrogenCheckbox(node); }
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
    buildTable();
    applyStyles();
    refreshToolbar();
  }

  function remember() {
    if (readOnly) { window.qchemPreviewUi = {showSymbols: showSymbols}; return; }
    window.qchemBuilderUi = {tool: tool, element: element, modes: modes, autoHydrogen: autoHydrogen,
                             showSymbols: showSymbols};
  }

  function describeTool() {
    var entry = config.descriptions && config.descriptions[tool];
    if (entry && !Array.isArray(entry)) { entry = entry[modes[tool]]; }
    describe.textContent = entry ? entry[0] + '\uff1a' + entry[1] : '';
    describe.title = describe.textContent;
  }

  function refreshToolbar() {
    remember();
    describeTool();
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
    highlighted.forEach(function (i) { viewer.setStyle({index: i}, highlightStyle); });
    viewer.render();
    showInfo();
    showPanels();
    redraw();
  }
  // 数値調整・ラベル入替の入力欄を、現在の選択と値に合わせる
  function showPanels() {
    measurePanel.style.display = tool === 'measure' ? 'block' : 'none';
    swapPanel.style.display = tool === 'swap' && modes.swap === 'exchange' ? 'block' : 'none';
    batchPanel.style.display = tool === 'swap' && modes.swap === 'batch' ? 'flex' : 'none';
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
  }
  // ラベル一括変更の表を、現在の構造から作り直す(1原子1行、現在のラベルの昇順)
  function buildTable() {
    tableBody.textContent = '';
    tableRows = [];
    failure.textContent = '';
    if (!(tool === 'swap' && modes.swap === 'batch')) { return; }
    state.atoms.forEach(function (atom, i) {
      var tr = make('tr', '', tableBody);
      var cell = 'border:1px solid #ddd;padding:2px 6px;';
      var symbol = make('td', cell + 'cursor:pointer;text-align:center', tr);
      var current = make('td', cell + 'cursor:pointer;text-align:center', tr);
      var input = make('input', 'width:80px', make('td', cell + 'text-align:center', tr));
      symbol.textContent = atom.elem;
      current.textContent = String(i + 1);
      input.type = 'text';
      input.value = String(i + 1);
      input.setAttribute('inputmode', 'numeric');
      input.setAttribute('data-name', 'new-label-' + (i + 1));
      [symbol, current].forEach(function (node) { node.addEventListener('click', function () { highlightRow(i); }); });
      input.addEventListener('focus', function () { highlightRow(i); });
      input.addEventListener('input', function () { highlightRow(i); });
      tableRows.push({tr: tr, input: input});
    });
  }
  function highlightRow(i) {
    highlighted = [i];
    tableRows.forEach(function (row, k) { row.tr.style.outline = k === i ? '2px solid #2bb5ff' : ''; });
    applyStyles();
  }
  // 「原子ラベルを更新する」: ここで初めて入力値を検査する(1以上n以下の重複しない整数)
  updateButton.addEventListener('click', function () {
    var count = state.atoms.length, labels = [], bad = {}, seen = {};
    tableRows.forEach(function (row, i) {
      var text = row.input.value.trim();
      var value = /^[0-9]+$/.test(text) ? parseInt(text, 10) : NaN;
      labels.push(value);
      if (value >= 1 && value <= count) { seen[value] = (seen[value] || 0) + 1; } else { bad[i] = true; }
    });
    labels.forEach(function (value, i) { if (seen[value] > 1) { bad[i] = true; } });
    tableRows.forEach(function (row, i) { row.tr.style.background = bad[i] ? '#fdd' : ''; });
    if (Object.keys(bad).length) { failure.textContent = '更新に失敗しました'; return; }
    failure.textContent = '';
    send({op: 'relabel', labels: labels});
  });
  function bondOrder(pair) {
    var found = state.bonds.filter(function (b) { return b[0] === pair[0] && b[1] === pair[1]; })[0];
    return found ? found[2] : 1;
  }
  // 原子の名前(元素記号と原子ラベル。入力ファイルでの原子の順番)
  function atomName(i) { return state.atoms[i].elem + '(' + (i + 1) + ')'; }
  // 選択した原子の数値を、表示する文字列にする(例: H(2)-O(1)-H(3): 結合角 104.52°)
  function measureText(result) {
    var names = selectedAtoms.map(atomName).join('-');
    if (result.error) { return result.error; }
    var v = result.value, text;
    if (result.kind === 'distance') { text = '結合長 ' + v.toFixed(3) + ' \u00c5'; }
    else if (result.kind === 'angle') { text = '結合角 ' + v.toFixed(2) + '\u00b0'; }
    else { text = '二面角 ' + (v >= 0 ? '+' : '') + v.toFixed(2) + '\u00b0'; }
    return names + ': ' + text;
  }
  // 構造選択と表示専用で、原子を1個だけ選んでいる場合は、元素記号と原子ラベルを表示する。
  // 2〜4個選んでいる場合は、結合長・結合角・二面角を表示する(原子ラベルのスワップでは、1番目に選んだ原子を表示する)。
  function showInfo() {
    var index = null, text = '', failed = false;
    var selecting = (readOnly || tool === 'select') && !selectedBonds.length;
    if (selecting && selectedAtoms.length === 1) { index = selectedAtoms[0]; }
    if (tool === 'swap') { index = swapFirst; }
    if (index !== null) {
      text = '元素: ' + state.atoms[index].elem + '\u3000ラベル: ' + (index + 1);
    } else if (selecting && selectionMeasure && selectionMeasure.key === selectedAtoms.join(',')) {
      text = measureText(selectionMeasure);
      failed = !!selectionMeasure.error;
    }
    info.textContent = text;
    info.style.color = failed ? '#b42318' : '#222';
  }
  // 選択した原子が2〜4個のとき、結合長・結合角・二面角を、Python側に計算させて表示する
  function updateSelectionMeasure() {
    selectionMeasure = null;
    measureSeq += 1;
    var n = selectedAtoms.length;
    var active = (readOnly || tool === 'select') && !selectedBonds.length && orderKnown && n >= 2 && n <= 4;
    var connected = window.google && google.colab && google.colab.kernel && google.colab.kernel.invokeFunction;
    showInfo();
    if (!active || !config.callback || !connected) { return; }
    var indices = selectedAtoms.slice(), key = indices.join(','), seq = measureSeq;
    google.colab.kernel.invokeFunction(config.callback, [{op: 'measure_selection', indices: indices}], {})
      .then(function (result) {
        if (seq !== measureSeq) { return; }   // 選択が変わった後の、古い応答は使わない
        var data = result.data['application/json'] || {};
        selectionMeasure = {key: key, kind: data.measure ? data.measure.kind : '',
                            value: data.measure ? data.measure.value : 0, error: data.error || ''};
        showInfo();
      }).catch(function () {});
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
      var text = tool === 'swap' && !readOnly ? String(i + 1) :
        (showSymbols ? state.atoms[i].elem : '') + chargeText(state.atoms[i].q);
      if (!text) { return; }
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
    buildTable();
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
    orderKnown = true;
    selectionMeasure = null;
    measureSeq += 1;
    picked = {group: [], others: []};
    measured = null;
    swapFirst = null;
    highlighted = [];
    labelInput.value = '';
    pendingValue = null;
  }
  function select(found, keep) {
    if (!keep) { clearSelection(); }
    var before = selectedAtoms.length;
    found.atoms.forEach(function (i) {
      if (selectedAtoms.indexOf(i) < 0) { selectedAtoms.push(i); }
    });
    if (selectedAtoms.length - before > 1) { orderKnown = false; }   // 一度に複数の原子を選ぶと、選んだ順が決まらない
    found.bonds.forEach(function (bond) {
      if (!selectedBonds.some(function (b) { return b[0] === bond[0] && b[1] === bond[1]; })) {
        selectedBonds.push(bond);
      }
    });
    applyStyles();
    updateSelectionMeasure();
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
      else { selectionMeasure = null; measureSeq += 1; }   // 平行移動では選択を残すが、座標が変わる
      if (wasEmpty && (request.op === 'undo' || request.op === 'redo')) { fit(); } else { rebuild(); }
      if (request.op === 'translate' && !next.error) { updateSelectionMeasure(); }
    }
    if (request.op === 'cleanup' && !next.error) { showToast('構造を自動調整しました'); }
    if (request.op === 'relabel' && next.error) { failure.textContent = '更新に失敗しました'; }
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
  // ふつうの左ドラッグで、表示を回転する操作
  function dragRotates(g) {
    if (readOnly) { return true; }
    if (tool === 'select') { return modes.select === 'normal' && !isTranslate(g); }
    if (tool === 'bond') { return g.atom < 0 && !g.bond; }   // 原子も結合もない場所から始めたドラッグだけ
    return tool === 'charge' || tool === 'swap' ||
      (tool === 'erase' && modes.erase === 'normal') || (tool === 'measure' && modes.measure === 'normal');
  }
  function segmentsDistance(a, b, c, d) {
    if (crossing(a, b, c, d)) { return 0; }
    return Math.min(segmentDistance(a, c, d), segmentDistance(b, c, d), segmentDistance(c, a, b), segmentDistance(d, a, b));
  }
  // 原子団のドラッグで、軌跡の線分 a-b に触れた結合(水素との結合を除く)を、触れた結合の一覧に加える
  function touch(g, a, b) {
    state.bonds.forEach(function (bond) {
      if (state.atoms[bond[0]].elem === 'H' || state.atoms[bond[1]].elem === 'H') { return; }
      var reach = BOND_PX + 2 * (bond[2] - 1);
      var known = g.touched.some(function (t) { return t[0] === bond[0] && t[1] === bond[1]; });
      if (!known && segmentsDistance(a, b, g.atoms[bond[0]], g.atoms[bond[1]]) <= reach) {
        g.touched.push([bond[0], bond[1]]);
      }
    });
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
    } else if (tool === 'group') {   // 触れた結合を青く太く示し、軌跡を破線で描く
      ctx.save();
      ctx.setLineDash([]);
      ctx.lineWidth = 8;
      ctx.lineCap = 'round';
      ctx.strokeStyle = 'rgba(29,95,209,0.6)';
      g.touched.forEach(function (bond) {
        var a = g.atoms[bond[0]], b = g.atoms[bond[1]];
        ctx.beginPath();
        ctx.moveTo(a.x, a.y);
        ctx.lineTo(b.x, b.y);
        ctx.stroke();
      });
      ctx.restore();
      ctx.beginPath();
      g.path.forEach(function (point, k) { ctx[k ? 'lineTo' : 'moveTo'](point.x, point.y); });
      ctx.stroke();
    } else if (((tool === 'select' && modes.select === 'rect') || (tool === 'erase' && modes.erase === 'rect')) &&
               onEmpty) {
      ctx.strokeRect(g.start.x, g.start.y, p.x - g.start.x, p.y - g.start.y);
    } else if (tool === 'element' || (tool === 'bond' && g.atom >= 0 && modes.bond !== 'delete')) {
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
    var keep = g.shift || g.additive;   // クリックは Shift、ドラッグは Ctrl/Command で追加選択する
    if (!g.moved) {
      select(one, keep);
    } else if (isTranslate(g)) {
      var grabbed = state.atoms[g.atom];
      var target = planePoint(grabbed, {x: g.atoms[g.atom].x + p.x - g.start.x,
                                        y: g.atoms[g.atom].y + p.y - g.start.y});
      send({op: 'translate', atoms: selectedAtoms.slice(), vector: vectorFrom(grabbed, target)});
    } else if (modes.select === 'lasso') {
      var loop = loopOf(g.path);
      if (loop) { select(inside(function (q) { return inPolygon(q, loop); }, g.atoms), keep); }
    } else if (modes.select === 'rect' && g.atom < 0 && !g.bond) {
      select(inside(inRectangle(g.start, p), g.atoms), keep);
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

  // 結合のクリック、または原子から原子へのドラッグで、次数を変える(結合削除では、結合のクリックだけで削除する)
  function finishBond(g, p) {
    var order = BOND_ORDERS[modes.bond];
    if (!g.moved) {
      if (g.atom >= 0 || !g.bond) { return; }
      if (modes.bond === 'delete') { send({op: 'delete', atoms: [], bonds: [g.bond]}); }
      else { send({op: 'set_bond', first: g.bond[0], second: g.bond[1], order: order}); }
      return;
    }
    var end = hitAtom(p, g.atoms);
    if (modes.bond !== 'delete' && g.atom >= 0 && end >= 0 && end !== g.atom) {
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
    if (g.moved) {   // ドラッグで触れた結合を、すべて共有する環を追加する
      if (g.touched.length) { send({op: 'fuse_ring', ring: ring, bonds: g.touched}); }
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
    if (picked.group.length || modes.measure !== 'lasso') { return; }
    var loop = loopOf(g.path);
    if (loop) {
      var atoms = inside(function (q) { return inPolygon(q, loop); }, g.atoms).atoms;
      if (atoms.length) { measureRequest(atoms, []); }
    }
  }

  // 表示専用: 原子をクリックすると、その原子だけを選ぶ。Shift/Ctrl/Command+クリックで、選択に加える
  // (選択済みの原子なら、その原子だけ外す)。何もない場所のクリックで、全て解除する
  function finishPreview(g) {
    if (g.moved) { return; }
    var keep = g.shift || g.additive;
    if (g.atom < 0) {
      if (!keep) { clearSelection(); applyStyles(); }
      return;
    }
    if (!keep) { clearSelection(); selectedAtoms = [g.atom]; }
    else if (selectedAtoms.indexOf(g.atom) >= 0) { selectedAtoms.splice(selectedAtoms.indexOf(g.atom), 1); }
    else { selectedAtoms.push(g.atom); }
    applyStyles();
    updateSelectionMeasure();
  }

  // 交換: 2個の原子を順にクリックして、ラベルを入れ替える(一括変更は、右の表で行う)
  function finishSwap(g) {
    if (g.moved) { return; }
    if (modes.swap === 'batch') {   // 表の「変更後のラベル」に、カーソルを置く
      if (g.atom >= 0 && tableRows[g.atom]) {
        tableRows[g.atom].input.focus();
        tableRows[g.atom].input.select();
      }
      return;
    }
    if (modes.swap !== 'exchange') { return; }
    if (g.atom >= 0) {   // 数値入力欄の番号は、原子をクリックしたらリセットする
      labelInput.value = '';
      highlighted = [];
    }
    if (g.atom < 0 || g.atom === swapFirst) { swapFirst = null; }
    else if (swapFirst === null) { swapFirst = g.atom; }
    else { send({op: 'swap_labels', first: swapFirst, second: g.atom}); return; }
    applyStyles();
  }

  function pan(dx, dy) {
    viewer.translate(dx, -dy);   // 3Dmol.jsは、上向きを正とする
    redraw();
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
    if (e.button === 2) {
      gesture = {pan: true, last: p};
    } else if (e.button === 0 && e.altKey) {
      gesture = {rotate: true, last: p};
    } else if (e.button === 0 && !busy) {
      var atoms = projectAtoms();
      gesture = {start: p, path: [p], atoms: atoms, atom: hitAtom(p, atoms), bond: null,
                 moved: false, shift: e.shiftKey, additive: e.ctrlKey || e.metaKey, touched: []};
      if (gesture.atom < 0) { gesture.bond = hitBond(p, atoms); }
      if (tool === 'group') { touch(gesture, p, p); }
    } else {
      return;
    }
    overlay.setPointerCapture(e.pointerId);
  });
  overlay.addEventListener('pointermove', function (e) {
    if (!gesture) { return; }
    var p = pointerOf(e);
    if (!gesture.rotate && !gesture.pan && !gesture.moved && distance(p, gesture.start) > DRAG_PX) {
      gesture.moved = true;
      // Shift+ドラッグは平行移動、一部のツールのふつうのドラッグは回転にする
      if (gesture.shift) { gesture = {pan: true, last: gesture.start}; }
      else if (dragRotates(gesture)) { gesture = {rotate: true, last: gesture.start}; }
    }
    if (gesture.rotate || gesture.pan) {
      (gesture.rotate ? turn : pan)(p.x - gesture.last.x, p.y - gesture.last.y);
      gesture.last = p;
      return;
    }
    if (gesture.moved && tool === 'group') {
      touch(gesture, gesture.path[gesture.path.length - 1], p);
    }
    if (distance(p, gesture.path[gesture.path.length - 1]) > 3) { gesture.path.push(p); }
    redraw(gesture, p);
  });
  overlay.addEventListener('pointerup', function (e) {
    var g = gesture;
    gesture = null;
    redraw();
    if (!g || g.rotate || g.pan) { return; }
    var p = pointerOf(e);
    if (distance(p, g.path[g.path.length - 1]) > 0) { g.path.push(p); }
    if (readOnly) { finishPreview(g); }
    else if (tool === 'element') { finishElement(g, p); }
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
  if (!readOnly) { root.addEventListener('keydown', onKey); }

  refreshToolbar();
  fit();
  // 表示欄の大きさが決まった後に、元素記号の位置を合わせ直す
  window.requestAnimationFrame(function () { redraw(); });
}
