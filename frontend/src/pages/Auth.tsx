import {useCallback,useState} from 'react';
import {Link,useNavigate,useSearchParams} from 'react-router-dom';
import {ArrowRight,Check,Eye,EyeOff,Music2} from 'lucide-react';
import {useForm} from 'react-hook-form';
import {z} from 'zod';
import {zodResolver} from '@hookform/resolvers/zod';
import {api,errorMessage,User} from '../api';
import {useAuth} from '../App';
import {GoogleSignIn} from '../components/GoogleSignIn';

const authSchema=z.object({
  display_name:z.string().optional(),
  email:z.string().email('Enter a valid email address.'),
  username:z.string().optional(),
  password:z.string().min(8,'Use at least 8 characters.'),
});
type AuthValues=z.infer<typeof authSchema>;

export function AuthPage({mode}:{mode:'login'|'register'}){
  const form=useForm<AuthValues>({resolver:zodResolver(authSchema)});
  const [params]=useSearchParams();
  const [role,setRole]=useState<'musician'|'client'>(params.get('role')==='musician'?'musician':'client');
  const [show,setShow]=useState(false);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const {setUser}=useAuth();
  const navigate=useNavigate();
  const register=mode==='register';
  const googleClientId=import.meta.env.VITE_GOOGLE_CLIENT_ID as string|undefined;

  const googleCredential=useCallback(async(credential:string)=>{
    setBusy(true);
    setError('');
    try{
      const payload=register?{credential,role}:{credential};
      const {data}=await api.post('/auth/google/',payload);
      localStorage.setItem('instro_access',data.access);
      localStorage.setItem('instro_refresh',data.refresh);
      setUser(data.user as User);
      navigate('/dashboard',{replace:true});
    }catch(err){setError(errorMessage(err))}
    finally{setBusy(false)}
  },[navigate,register,role,setUser]);

  const submit=async(d:AuthValues)=>{
    setBusy(true);
    setError('');
    const username=d.username||d.email;
    if(register&&!d.username){setError('Choose a username for your account.');setBusy(false);return}
    try{
      if(register)await api.post('/auth/register/',{username,email:d.email,password:d.password,display_name:d.display_name,role});
      const pair=(await api.post('/auth/token/',{email:d.email,password:d.password})).data;
      localStorage.setItem('instro_access',pair.access);
      localStorage.setItem('instro_refresh',pair.refresh);
      const me=(await api.get('/auth/me/')).data as User;
      setUser(me);
      navigate('/dashboard');
    }catch(err){setError(errorMessage(err))}
    finally{setBusy(false)}
  };

  return <section className="auth-layout">
    <div className="auth-art">
      <div className="auth-art-top"><Link to="/" className="brand"><span className="brand-mark"><Music2 size={18}/></span>INSTRO<span className="brand-dot">.</span></Link><span className="eyebrow">A SPACE FOR YOUR SOUND</span></div>
      <div className="auth-art-copy"><div className="auth-graphic"><div className="auth-orbit orbit1"/><div className="auth-orbit orbit2"/><Music2 size={48}/></div><h2>Make room<br/>for <em>what you play.</em></h2><p>Discover. Connect. Book.</p></div>
      <span className="auth-art-foot">INSTRUMENTALISTS, IN THEIR ELEMENT.</span>
    </div>
    <div className="auth-form-side"><div className="auth-form-wrap">
      <div className="auth-mobile-logo"><Link to="/" className="brand"><span className="brand-mark"><Music2 size={18}/></span>INSTRO<span className="brand-dot">.</span></Link></div>
      <span className="eyebrow">{register?'JOIN INSTRO':'WELCOME BACK'}</span>
      <h1>{register?'Your next chapter starts here.':'Good to have you back.'}</h1>
      <p>{register?'Create your account and find your place in the music.':'Log in to manage your profile and bookings.'}</p>
      {register&&<div className="role-switch"><button className={role==='client'?'selected':''} onClick={()=>setRole('client')} type="button"><span className="role-icon">⌕</span><b>I'm looking to hire</b><small>Client account</small>{role==='client'&&<Check size={16}/>}</button><button className={role==='musician'?'selected':''} onClick={()=>setRole('musician')} type="button"><span className="role-icon"><Music2 size={18}/></span><b>I'm a musician</b><small>Instrumentalist account</small>{role==='musician'&&<Check size={16}/>}</button></div>}
      <GoogleSignIn clientId={googleClientId} disabled={busy} onCredential={googleCredential}/>
      <form className="auth-form" onSubmit={form.handleSubmit(submit)}>
        {register&&<label>Your name<input {...form.register('display_name')} required autoComplete="name" placeholder="How should we call you?"/></label>}
        <label>Email address<input {...form.register('email')} type="email" required autoComplete="email" placeholder="you@example.com"/></label>
        {register&&<label>Username<input {...form.register('username')} required autoComplete="username" placeholder="Choose a username"/></label>}
        <label>Password<div className="password-wrap"><input {...form.register('password')} type={show?'text':'password'} required minLength={8} autoComplete={register?'new-password':'current-password'} placeholder="At least 8 characters"/><button type="button" onClick={()=>setShow(!show)} aria-label="Toggle password visibility">{show?<EyeOff size={17}/>:<Eye size={17}/>}</button></div></label>
        {(error||form.formState.errors.email?.message||form.formState.errors.password?.message)&&<div className="error-banner">{error||form.formState.errors.email?.message||form.formState.errors.password?.message}</div>}
        <button className="button button-dark auth-submit" disabled={busy}>{busy?'Please wait…':register?'Create your account':'Log in'} <ArrowRight size={16}/></button>
      </form>
      <p className="auth-toggle">{register?'Already have an account?':'New to Instro?'} <Link to={register?'/login':'/register'}>{register?'Log in':'Create an account'}</Link></p>
      <small className="auth-terms">By continuing, you agree to use Instro to connect around instrumental music.</small>
    </div></div>
  </section>;
}
