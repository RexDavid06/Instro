import {FormEvent,useEffect,useRef,useState} from 'react';
import {Check,MessageSquare,Send,X} from 'lucide-react';
import {errorMessage,FeedbackCategory,submitFeedback} from '../api';

const categories:{value:FeedbackCategory;label:string}[]=[
  {value:'bug_report',label:'Bug Report'},
  {value:'feature_suggestion',label:'Feature Suggestion'},
  {value:'general_feedback',label:'General Feedback'},
  {value:'user_safety_report',label:'User or Safety Report'},
];

export function FeedbackDialog({open,onClose}:{open:boolean;onClose:()=>void}){
  const [category,setCategory]=useState<FeedbackCategory>('general_feedback');
  const [subject,setSubject]=useState('');
  const [description,setDescription]=useState('');
  const [loading,setLoading]=useState(false);
  const [success,setSuccess]=useState(false);
  const [error,setError]=useState('');
  const inFlight=useRef(false);

  useEffect(()=>{
    if(!open)return;
    const key=(event:KeyboardEvent)=>{if(event.key==='Escape'&&!loading)onClose()};
    window.addEventListener('keydown',key);
    return()=>window.removeEventListener('keydown',key);
  },[open,loading,onClose]);

  useEffect(()=>{if(open){setCategory('general_feedback');setSubject('');setDescription('');setError('');setSuccess(false)}},[open]);
  if(!open)return null;

  async function handleSubmit(event:FormEvent<HTMLFormElement>){
    event.preventDefault();
    if(inFlight.current)return;
    if(!subject.trim()||!description.trim()){setError('Add a subject and description before sending.');return}
    inFlight.current=true;setLoading(true);setError('');
    const info=[navigator.userAgent,navigator.platform?`Platform: ${navigator.platform}`:'',navigator.language?`Language: ${navigator.language}`:'',`Viewport: ${window.innerWidth}x${window.innerHeight}`].filter(Boolean).join(' | ').slice(0,500);
    try{
      await submitFeedback({category,subject:subject.trim(),description:description.trim(),page_url:window.location.pathname.slice(0,500),device_info:info});
      setSubject('');setDescription('');setSuccess(true);
    }catch(e){setError(errorMessage(e))}finally{inFlight.current=false;setLoading(false)}
  }

  return <div className="feedback-backdrop" onMouseDown={event=>{if(event.target===event.currentTarget&&!loading)onClose()}}>
    <section className="feedback-modal" role="dialog" aria-modal="true" aria-labelledby="feedback-title">
      <button type="button" className="feedback-close" onClick={onClose} disabled={loading} aria-label="Close feedback"><X size={19}/></button>
      {success?<div className="feedback-success" role="status"><span className="feedback-success-icon"><Check size={23}/></span><span className="eyebrow">BETA FEEDBACK</span><h2 id="feedback-title">Thanks for sharing.</h2><p>Thank you for helping us improve Instro! Your feedback has been received.</p><button type="button" className="button button-lime" onClick={onClose}>Done</button></div>:<>
        <span className="eyebrow"><MessageSquare size={13}/> BETA FEEDBACK</span>
        <h2 id="feedback-title">Help us improve Instro</h2>
        <p className="feedback-intro">Tell us what’s working, what isn’t, or what you’d love to see.</p>
        <form className="feedback-form" onSubmit={handleSubmit} noValidate>
          <label>Category<select aria-label="Category" value={category} onChange={event=>setCategory(event.target.value as FeedbackCategory)} required>{categories.map(item=><option key={item.value} value={item.value}>{item.label}</option>)}</select></label>
          <label>Subject<input aria-label="Subject" value={subject} onChange={event=>setSubject(event.target.value)} maxLength={160} placeholder="A short summary" required/></label>
          <label>Description<textarea aria-label="Description" value={description} onChange={event=>setDescription(event.target.value)} maxLength={5000} rows={5} placeholder="What happened? Include the steps or details that would help us understand." required/></label>
          {error&&<div className="feedback-error" role="alert">{error}</div>}
          <div className="feedback-actions"><button type="button" className="button button-outline" onClick={onClose} disabled={loading}>Cancel</button><button type="submit" className="button button-lime" disabled={loading}>{loading?'Sending…':<>Send feedback <Send size={14}/></>}</button></div>
        </form>
      </>}
    </section>
  </div>;
}
