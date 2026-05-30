import React, {useState} from 'react'

export default function App(){
  const [prompt, setPrompt] = useState('')
  const [resp, setResp] = useState(null)
  const [loading, setLoading] = useState(false)

  async function submit(e){
    e.preventDefault()
    setLoading(true)
    try{
      const r = await fetch('/api/v1/agent/predict', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({prompt})})
      const j = await r.json()
      setResp(j)
    }catch(err){
      setResp({error: String(err)})
    }finally{ setLoading(false) }
  }

  return (
    <div style={{padding:20, fontFamily:'Arial'}}>
      <h1>Riftbound Agent UI</h1>
      <form onSubmit={submit}>
        <textarea rows={4} cols={60} value={prompt} onChange={(e)=>setPrompt(e.target.value)} placeholder="Ask about decks, collectibility, or market" />
        <br />
        <button type="submit" disabled={loading}>Run</button>
      </form>
      <div style={{marginTop:20}}>
        <h2>Response</h2>
        <pre style={{background:'#f6f8fa', padding:10}}>{resp ? JSON.stringify(resp, null, 2) : 'No response yet'}</pre>
      </div>
    </div>
  )
}
