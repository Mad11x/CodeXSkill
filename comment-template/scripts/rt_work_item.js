// Runs inside the RT origin in a dedicated WebKit content world.
async function runRT(input, create = false) {
  let attempted = false, saved = null
  const fail = message => { throw new Error(message) }
  const clean = s => String(s || '').trim().toLowerCase()
  const active = o => o.is_active !== false && !o.is_archived && !o.archived_at && !o.deleted_at
  const one = (values, key) => {
    if (values.length !== 1 || !values[0].id) fail(key + ': expected one active match, found ' + values.length)
    return values[0]
  }
  const part = value => {
    if (!value || ['.', '..'].includes(value)) fail('Invalid RT path')
    return encodeURIComponent(value)
  }
  async function api(path, body, list = false) {
    const headers = {Accept:list ? 'application/vnd.rt.v2+json' : 'application/json'}
    if (body && !create) fail('Read-only check')
    if (body && path.endsWith('/work-items/')) {
      headers['X-Work-Item-Source'] = crypto.randomUUID()
      headers['X-Work-Item-Request'] = crypto.randomUUID()
    }
    if (body) headers['Content-Type'] = 'application/json'
    const response = await fetch(path, {method:body ? 'POST' : 'GET', headers,
      credentials:'same-origin', mode:'same-origin', redirect:'error', cache:'no-store',
      signal:AbortSignal.timeout(35000), body:body ? JSON.stringify(body) : undefined})
    if (!response.ok) {
      let fields = []
      if (response.status === 400) {
        const error = await response.json().catch(() => null)
        fields = Object.keys(error || {}).filter(k => /^[a-z_]{2,40}$/.test(k))
      }
      fail(path.split('?')[0] + ' HTTP ' + response.status + ' ' + fields.join(', '))
    }
    if (body && path.endsWith('/modules/')) return
    return response.json()
  }
  async function catalog(path, params = {}) {
    const rows = []
    for (;;) {
      const query = new URLSearchParams({paginate:'offset',offset:rows.length,per_page:100,count:false,...params})
      const page = await api(path+'?'+query, null, true)
      if (!Array.isArray(page.data)) fail('Invalid RT directory page')
      rows.push(...page.data)
      if (page.next == null) return rows
      if (!page.data.length || page.next !== rows.length || page.next > 10000) fail('Invalid RT pagination')
    }
  }
  try {
    if (location.origin !== 'https://rt.utui.cc') fail('Unexpected RT origin')
    // Check the visible Reason before network requests or HTML escaping.
    const reason = create ? input.reason?.trim() : ''
    if (create) {
      if (!reason || /[\r\n]/.test(reason) || /^Reason\s*:/i.test(reason))
        fail('Provide one English RT reason without the Reason label')
      if ([...reason].length > 120) fail('Rewrite RT reason in 120 characters or fewer, including spaces')
    }
    // Restrict writes to the verified MS / DE4 project even if a name is reused.
    const projects = await catalog('/api/v2/workspaces/MS/projects/')
    const project = one(projects.filter(p=>active(p) && p.id==='7229e05c-e4e2-5e0b-bb2f-77fc426e1e12'
      && [p.identifier,p.name].some(v=>clean(v)==='de4')), 'MS / DE4')
    const base = '/api/v2/workspaces/MS/projects/'+part(project.id)+'/'
    const [mods, props, rules, states, types, members] = await Promise.all([
      catalog(base+'modules/creation-options/', {search:'Others'}),
      catalog(base+'work-item-properties/', {include_inactive:true}),
      api(base+'work-item-creation-requirements/'),
      catalog(base+'states/'),
      catalog(base+'work-item-types/'),
      catalog(base+'members/', {picker:'assignee', search:'MadMa'})
    ])
    const module = one(mods.filter(m=>active(m) && clean(m.name)==='others'), 'Modules / Others')
    // The project assignee picker returns user IDs, not membership IDs.
    const assignee = one(members.filter(m=>active(m) && m.account_active !== false &&
      !m.suspended_at && clean(m.display_name)==='madma'), 'DE4 Assignees / MadMa')
    const custom = {}, selected = {}
    for (const [key, value] of [['platforms','Flutter'],['category','SM iOS'],['site','sm']]) {
      const id = rules.fields?.[key] || rules.fields?.[key+'s']
      const names = key==='site' ? ['site','sites'] : [key]
      const field = one(props.filter(f=>active(f) && (id ? f.id===id : names.includes(clean(f.display_name || f.name)))),key)
      if (field.property_type !== 'OPTION') fail('Unexpected field type for '+key)
      const exclude = field.settings?.create_excluded_option_ids || []
      const option = one((field.options || []).filter(o=>active(o) && clean(o.name)===clean(value) && !exclude.includes(o.id)),key+' / '+value)
      custom[field.id] = field.is_multi ? [option.id] : option.id
      selected[key] = value
    }
    if (Object.keys(custom).length !== 3) fail('Expected three distinct RT fields')
    const state = one(states.filter(s=>s.default && active(s)),'Default state')
    const payload = {project_id:project.id, module_ids:[module.id], assignee_ids:[assignee.id], custom_fields:custom,
      state_id:state.id,priority:project.default_priority || 'none',type_id:null}
    if (Object.keys(rules.configuration_errors || {}).length) fail('RT project configuration error')
    const defaults = types.filter(t=>t.is_default && active(t))
    payload.type_id = one(defaults, 'Default type').id
    const info = {project:'DE4',module:module.name, ...selected, endpoint:base+'work-items/'}
    if (!create) return {...info,check:true,assignee:assignee.display_name,state:state.name,type:defaults[0].name,
      priority:payload.priority,required:rules.native_required_fields || []}

    // Render the RT opening and the one styled prompt as safe rich text.
    function field(k) {
      const text = input[k]?.trim()
      if (!text || /[\r\n]/.test(text)) fail('Missing or invalid '+k)
      return text
    }
    const escape = s => s.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
    function link(k) {
      const s = field(k)
      if (s === 'XXX') return s
      const url = new URL(s)
      if (url.protocol!=='https:' || url.username || url.password) fail('Invalid '+k+' URL')
      return '<a href="'+escape(url.href)+'">'+escape(s)+'</a>'
    }
    const title = field('title').replace(/^(?:SeniorMatch\s*-\s*)+/i, '')
    if (!title) fail('Missing RT title after SeniorMatch-')
    payload.name = 'SeniorMatch-' + title
    if (payload.name.length>255) fail('RT title too long')
    const suggestion = field('suggestion').replace(/^(?:Content:\s*)+/i,'')
    if (!suggestion) fail('Missing RT suggestion')
    payload.description_html = [
      'Content: '+escape(suggestion),
      'Reason: '+escape(reason),
      'Before: '+link('before'),
      'After:fix it',
      'Mockup from ChatGPT: '+link('mockup')+'<br>Prompts: Generate 10 distinctly different artistic high-end '+escape(field('style'))+'-style mockups with a white background and present them together in a single image.'
    ].map(line=>'<p>'+line+'</p>').join('')

    // Evaluate conditional requirements without creating a draft.
    const value = key => key.startsWith('custom:') ? custom[key.slice(7)] : payload[key]
    const conditions = rules.workflow_condition_fields || []
    if (conditions.length) {
      const draft = Object.fromEntries(conditions.map(k=>[k, value(k) ?? null]))
      Object.assign(rules, await api(base+'work-item-creation-requirements/evaluate/',draft))
    }
    const native = {state:'state_id',type:'type_id',assignees:'assignee_ids',cycle:'cycle_id',modules:'module_ids',
      labels:'label_ids',estimate:'estimate_point',parent:'parent_id'}
    const required = new Set([...(rules.native_required_fields||[]),...(rules.workflow_required_fields||[])])
    if (rules.enabled && rules.category_label_prefix) required.add('labels')
    if (rules.requires_improvement_type && rules.improvement_type_ids?.includes(payload.type_id))
      required.add('custom:'+rules.fields.improvement_type)
    const missing = [...required].filter(k=>{
      const v = value(native[k] || k)
      return !v || v==='none' || (Array.isArray(v) && !v.length)
    })
    if (missing.length) fail('Required: '+missing.map(k=>props.find(f=>'custom:'+f.id===k)?.display_name || k).join(', '))

    attempted = true
    const result = await api(info.endpoint,payload)
    if (!result.id || result.project_id !== project.id) fail('Invalid creation response')
    saved = location.origin+'/MS/projects/'+part(project.id)+'/issues/'+part(result.id)
    const verification = []
    if (!Array.isArray(result.assignee_ids) || result.assignee_ids.length !== 1 ||
        result.assignee_ids[0] !== assignee.id) verification.push('Assignees / MadMa')
    if (!result.module_ids?.includes(module.id)) {
      // The RT UI links the module separately when creation omitted the relation.
      await api(info.endpoint+part(result.id)+'/modules/',{module_ids:[module.id],removed_module_ids:[]})
    }
    const values = await catalog(info.endpoint+part(result.id)+'/work-item-properties/')
    for (const [key, expected] of Object.entries(custom)) {
      const actual = values.find(v=>v.property_id===key)?.value
      if (JSON.stringify(actual)!==JSON.stringify(expected))
        verification.push(props.find(f=>f.id===key)?.display_name || key)
    }
    if (verification.length) fail('Check '+verification.join(', '))
    return {project:'DE4', id:result.id, url:saved}
  } catch (e) {
    return {error:(saved ? 'Created: '+saved+'; verify fields. ' :
      attempted ? 'Creation unconfirmed. Check DE4 before retrying. ' : 'No item submitted. ') + e.message}
  }
}
