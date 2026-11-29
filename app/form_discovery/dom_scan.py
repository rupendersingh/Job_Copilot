"""Read-only browser access for form discovery.

The scan runs one ``page.evaluate`` call. The script never reads the ``value``,
``checked`` or ``files`` state of a form control. It never focuses, clicks,
types, dispatches events or submits. The only attribute named ``value`` it
reads is the caption of ``<input type=submit|button|reset>`` and whether an
``<option>`` value is empty (to flag placeholder options); neither is returned
as a value.
"""

from __future__ import annotations

from playwright.sync_api import Page

from app.form_discovery.models import RawPageScan

_SCAN_SCRIPT = r"""
(workday = false) => {
  const norm = (s) => (s || '').replace(/\s+/g, ' ').trim();
  const cleanText = (el) => {
    if (!el) return '';
    const clone = el.cloneNode(true);
    clone.querySelectorAll('input,select,textarea,button,script,style').forEach((n) => n.remove());
    if (workday) clone.querySelectorAll('[data-automation-id="promptAriaInstruction"], [data-automation-id="promptSelectionLabel"], [data-automation-id="selectedItemList"], [data-automation-id="errorMessage"], [role="alert"], [role="option"]').forEach((n) => n.remove());
    return norm(clone.textContent);
  };
  const isVisible = (el) => {
    if (el.tagName === 'INPUT' && (el.type || '').toLowerCase() === 'hidden') return false;
    if (typeof el.checkVisibility === 'function') {
      return el.checkVisibility({ visibilityProperty: true, checkVisibilityCSS: true });
    }
    const style = getComputedStyle(el);
    return el.getClientRects().length > 0 && style.visibility !== 'hidden' && style.display !== 'none';
  };
  const textByIds = (ids) => norm(ids.split(/\s+/).map((id) => cleanText(document.getElementById(id))).join(' '));
  const forms = Array.from(document.forms);
  const formIndex = (el) => {
    const form = el.form || el.closest('form');
    const index = form ? forms.indexOf(form) : -1;
    return index >= 0 ? index : null;
  };
  const attr = (el, name) => {
    const value = el.getAttribute(name);
    return value === null ? null : value;
  };

  const labelCandidates = (el, isButton) => {
    const out = [];
    if (workday) {
      // Associated question text only: a button's accessible name can be its answer.
      const ids = (el.getAttribute('aria-labelledby') || '').split(/\s+/);
      const refs = ids.map((id) => document.getElementById(id)).filter((n) =>
        n && n !== el && !el.contains(n) && !n.contains(el) && n.matches('label,legend'));
      const text = norm(refs.map(cleanText).join(' '));
      if (text) out.push({source: 'aria_labelledby', text});
      for (const label of document.querySelectorAll('label')) {
        if ((el.id && label.htmlFor === el.id) || label.contains(el))
          out.push({source: 'label_for', text: cleanText(label)});
      }
      const field = el.closest('[data-automation-id^="formField-"]');
      const legend = el.closest('fieldset')?.querySelector(':scope > legend');
      const question = legend || field?.querySelector('label,legend');
      if (question) out.push({source: 'fieldset_legend', text: cleanText(question)});
      return out.filter((c) => c.text);
    }
    const labelledBy = el.getAttribute('aria-labelledby');
    if (labelledBy) out.push({ source: 'aria_labelledby', text: textByIds(labelledBy) });
    const ariaLabel = el.getAttribute('aria-label');
    if (ariaLabel) out.push({ source: 'aria_label', text: norm(ariaLabel) });
    if (isButton) {
      const caption = el.tagName === 'BUTTON' ? cleanText(el) : norm(el.getAttribute('value'));
      if (caption) out.push({ source: 'content', text: caption });
    } else if (el.labels) {
      for (const label of el.labels) {
        out.push({ source: label.contains(el) ? 'label_wrap' : 'label_for', text: cleanText(label) });
      }
    } else {
      const wrap = el.closest('label');
      if (wrap) out.push({ source: 'label_wrap', text: cleanText(wrap) });
    }
    const title = el.getAttribute('title');
    if (title) out.push({ source: 'title', text: norm(title) });
    const placeholder = el.getAttribute('placeholder');
    if (placeholder) out.push({ source: 'placeholder', text: norm(placeholder) });
    return out.filter((candidate) => candidate.text);
  };

  const groupInfo = (el) => {
    const group = el.closest('[role="radiogroup"],[role="group"],fieldset');
    if (!group) return { candidates: [], ariaRequired: null };
    const out = [];
    const labelledBy = group.getAttribute('aria-labelledby');
    if (labelledBy) out.push({ source: 'aria_labelledby', text: textByIds(labelledBy) });
    const ariaLabel = group.getAttribute('aria-label');
    if (ariaLabel) out.push({ source: 'aria_label', text: norm(ariaLabel) });
    if (group.tagName === 'FIELDSET') {
      const legend = group.querySelector(':scope > legend');
      if (legend) out.push({ source: 'fieldset_legend', text: cleanText(legend) });
    }
    return { candidates: out.filter((c) => c.text), ariaRequired: attr(group, 'aria-required') };
  };

  const nativeSelector = 'input,select,textarea,button';
  const customSelector = [
    '[role="textbox"]', '[role="combobox"]', '[role="listbox"]', '[role="checkbox"]', '[role="radio"]',
    '[role="switch"]', '[role="slider"]', '[role="spinbutton"]', '[role="searchbox"]',
    '[contenteditable]:not([contenteditable="false"])',
  ].join(',');

  const controls = [];
  const fullDate = (el) => !!workday && el.matches('[data-automation-id="dateInputWrapper"][role="group"][id]') &&
    el.closest('[data-automation-id="applyFlowPrimaryQuestionsPage"], [data-automation-id="applyFlowVoluntaryDisclosuresPage"]') &&
    !el.querySelector('input[type="password"],input[autocomplete="one-time-code"]') &&
    [...el.querySelectorAll('input')].every(input=>['text','number'].includes(input.type)) &&
    ![...el.querySelectorAll('input')].some(input=>/otp|one[_-]?time|verification[_-]?code/i.test((input.id||'')+' '+(input.name||''))) &&
    el.querySelectorAll('input').length === 3 && ['Month','Day','Year'].every(part =>
      el.querySelectorAll('input[role="spinbutton"][data-automation-id="dateSection'+part+'-input"][id]').length === 1);
  for (const el of document.querySelectorAll(nativeSelector + ',' + customSelector + (workday ? ',[data-automation-id="dateInputWrapper"][role="group"]' : ''))) {
    const dateGroup = fullDate(el);
    if (workday && !dateGroup && fullDate(el.closest('[data-automation-id="dateInputWrapper"]') || document.documentElement)) continue;
    const isNative = el.matches(nativeSelector);
    if (!isNative && !dateGroup && el.querySelector(nativeSelector)) continue;  // container of a native control
    const tag = el.tagName.toLowerCase();
    let type = null;
    if (tag === 'input' || tag === 'button') type = (el.type || '').toLowerCase() || null;
    if (tag === 'select') type = el.multiple ? 'select-multiple' : 'select-one';
    const phoneType = !!workday && el.matches('button[type="button"][id="phoneNumber--phoneType"][name="phoneType"][aria-haspopup="listbox"]') &&
      !!el.closest('[data-automation-id="applyFlowMyInfoPage"]');
    const uploadWrapper = workday && el.closest('[data-automation-id="attachments-FileUpload"]');
    const resume = !!uploadWrapper && el.matches('input[type="file"][data-automation-id="file-upload-input-ref"]') &&
      !!el.closest('[data-automation-id="applyFlowMyExpPage"]') &&
      uploadWrapper.querySelectorAll('input[type="file"]').length === 1 &&
      uploadWrapper.querySelectorAll('button[type="button"][id="resumeAttachments--attachments"][data-automation-id="select-files"]').length === 1;
    if (phoneType) type = 'workday-phone-type';
    if (dateGroup) type = 'workday-full-date';
    if (resume) type = 'workday-resume';
    if (workday) {
      const phoneButton = document.querySelector('button[id="phoneNumber--phoneType"][name="phoneType"][aria-haspopup="listbox"]');
      if (el.matches('[role="listbox"][id]') && phoneButton?.getAttribute('aria-controls') === el.id) continue;
      // The selected-items display is part of the search widget, not a choice field.
      if (!isNative && el.closest('[data-automation-id="selectedItemList"]')) continue;
      // Observed dropdowns have an anonymous, explicitly hidden text helper.
      // Retain named, labelled and authentication inputs for normal inspection.
      if (el.matches('input[hidden][type="text"]') &&
          !el.matches('[id],[name],[autocomplete],[aria-label],[aria-labelledby],[data-automation-id]') &&
          !el.labels?.length && el.previousElementSibling?.matches('button[aria-haspopup="listbox"]')) continue;
    }
    const isButton = tag === 'button' || (tag === 'input' && ['submit', 'button', 'reset', 'image'].includes(type));
    const isGroupable = tag === 'input' && (type === 'radio' || type === 'checkbox' || type === 'file');
    const group = isGroupable ? groupInfo(el) : { candidates: [], ariaRequired: null };
    if (workday && isGroupable) group.candidates = labelCandidates(el, false).filter((c) => c.source === 'fieldset_legend');
    const options = tag === 'select'
      ? Array.from(el.options).map((o) => ({
          label: norm(o.label || o.textContent),
          is_placeholder: o.getAttribute('value') === '',
          disabled: o.disabled,
        }))
      : [];
    controls.push({
      index: controls.length,
      tag,
      type,
      role: attr(el, 'role'),
      name: attr(el, 'name'),
      element_id: el.id || null,
      form_index: formIndex(el),
      label_candidates: resume ? [{source:'label_for',text:'Resume'}] : labelCandidates(el, isButton),
      group_label_candidates: group.candidates,
      group_aria_required: group.ariaRequired,
      required_attribute: el.hasAttribute('required') || (!!dateGroup && !!el.querySelector('input[required]')),
      aria_required: dateGroup && el.querySelector('input[aria-required="true"]') ? 'true' : attr(el, 'aria-required'),
      autocomplete: attr(el, 'autocomplete'),
      aria_hidden: !resume && el.closest('[aria-hidden="true"]') !== null,
      tabindex: resume ? null : attr(el, 'tabindex'),
      visible: resume ? isVisible(uploadWrapper.querySelector('button[data-automation-id="select-files"]')) : isVisible(el),
      disabled: (isNative ? el.matches(':disabled') : el.getAttribute('aria-disabled') === 'true') || (!!dateGroup && !!el.querySelector('input:disabled')),
      multiple: tag === 'select' || resume ? el.multiple : false,
      accept: tag === 'input' && (type === 'file' || resume) ? attr(el, 'accept') : null,
      options: phoneType ? ['Fax','Landline','Mobile','Pager'].map(label=>({label,is_placeholder:false,disabled:false})) : options,
      is_custom: !(phoneType || dateGroup || resume) && (!isNative || (!!workday && (
        el.matches('select, [aria-haspopup], [role="spinbutton"], [role="combobox"], input[type="file"]') ||
        el.closest('[data-automation-id="multiSelectContainer"], [data-automation-id="multiselectInputContainer"], [data-automation-id="dateInputWrapper"]') !== null))),
    });
  }

  const captcha = [];
  let otherIframes = 0;
  for (const frame of document.querySelectorAll('iframe')) {
    const src = (frame.getAttribute('src') || '').toLowerCase();
    const title = (frame.getAttribute('title') || '').toLowerCase();
    let provider = null;
    if (src.includes('recaptcha') || title.includes('recaptcha')) provider = 'recaptcha';
    else if (src.includes('hcaptcha') || title.includes('hcaptcha')) provider = 'hcaptcha';
    else if (src.includes('challenges.cloudflare.com') || src.includes('turnstile')) provider = 'turnstile';
    if (!provider) { otherIframes += 1; continue; }
    const rect = frame.getBoundingClientRect();
    const shown = isVisible(frame) && rect.width > 0 && rect.height > 0;
    captcha.push({ provider, visible_challenge: shown && !src.includes('size=invisible') });
  }
  if (document.querySelector('.grecaptcha-badge, .g-recaptcha[data-size="invisible"]')) {
    captcha.push({ provider: 'recaptcha', visible_challenge: false });
  }

  return {
    title: workday ? '' : document.title || '',
    final_url: location.href,
    form_count: forms.length,
    controls,
    captcha_indicators: captcha,
    other_iframe_count: otherIframes,
  };
}
"""


# Approved 2026-11-09: a bounded, passive wait so late-rendering controls and
# security indicators (e.g. an invisible reCAPTCHA badge) can appear before the scan.
# It is a hard upper limit; callers may shorten it (tests) but never lengthen it.
PRE_SCAN_WAIT_MS = 2_000


def scan_page(page: Page, wait_ms: int = PRE_SCAN_WAIT_MS) -> RawPageScan:
    """Return read-only control evidence for the loaded page.

    After the ``load`` event the scan waits at most ``PRE_SCAN_WAIT_MS`` using
    Playwright's passive timer. The wait never clicks, focuses, types, scrolls or
    otherwise touches a control.
    """
    page.wait_for_load_state("load")
    bounded_wait = max(0, min(wait_ms, PRE_SCAN_WAIT_MS))
    if bounded_wait:
        page.wait_for_timeout(bounded_wait)
    return RawPageScan.model_validate(page.evaluate(_SCAN_SCRIPT))
