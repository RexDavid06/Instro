import {afterEach,describe,expect,it,vi} from 'vitest';
import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react';
import {MemoryRouter,Route,Routes} from 'react-router-dom';
import {api,User} from '../api';
import {AuthContext,Guard} from '../App';
import {AuthPage} from '../pages/Auth';

const user:User={id:4,username:'keys-player',email:'keys@example.com',display_name:'Keys Player',role:'musician'};
function renderAuth(mode:'login'|'register',setUser=vi.fn()){
  return render(<MemoryRouter><AuthContext.Provider value={{user:null,setUser,logout:vi.fn()}}><AuthPage mode={mode}/></AuthContext.Provider></MemoryRouter>);
}
afterEach(()=>{cleanup();localStorage.clear()});

describe('authentication flows',()=>{
  it('registers a musician, obtains JWTs, and loads the current user',async()=>{
    const post=vi.spyOn(api,'post').mockImplementation(async(url)=>({data:url==='/auth/token/'?{access:'access-token',refresh:'refresh-token'}:{id:4}} as never));
    vi.spyOn(api,'get').mockResolvedValue({data:user} as never);
    const setUser=vi.fn();renderAuth('register',setUser);
    fireEvent.click(screen.getByText("I'm a musician"));
    fireEvent.change(screen.getByLabelText('Your name'),{target:{value:'Keys Player'}});
    fireEvent.change(screen.getByLabelText('Email address'),{target:{value:'keys@example.com'}});
    fireEvent.change(screen.getByLabelText('Username'),{target:{value:'keys-player'}});
    fireEvent.change(screen.getByLabelText('Password'),{target:{value:'StrongerPass#44'}});
    fireEvent.click(screen.getByRole('button',{name:/Create your account/}));
    await waitFor(()=>expect(setUser).toHaveBeenCalledWith(user));
    expect(post).toHaveBeenNthCalledWith(1,'/auth/register/',expect.objectContaining({role:'musician',username:'keys-player'}));
    expect(localStorage.getItem('instro_access')).toBe('access-token');
    expect(localStorage.getItem('instro_refresh')).toBe('refresh-token');
  });
  it('validates short passwords before sending login requests',async()=>{
    const post=vi.spyOn(api,'post');renderAuth('login');
    fireEvent.change(screen.getByLabelText('Email address'),{target:{value:'client@example.com'}});
    fireEvent.change(screen.getByLabelText('Password'),{target:{value:'short'}});
    fireEvent.click(screen.getByRole('button',{name:/Log in/}));
    await waitFor(()=>expect(screen.getByText('Use at least 8 characters.')).toBeInTheDocument());
    expect(post).not.toHaveBeenCalled();
  });
  it('sends email and password for password login',async()=>{
    const post=vi.spyOn(api,'post').mockImplementation(async(url)=>({data:url==='/auth/token/'?{access:'access-token',refresh:'refresh-token'}:{}} as never));
    vi.spyOn(api,'get').mockResolvedValue({data:user} as never);
    renderAuth('login');
    fireEvent.change(screen.getByLabelText('Email address'),{target:{value:'owner@example.com'}});
    fireEvent.change(screen.getByLabelText('Password'),{target:{value:'UniquePassword#92'}});
    fireEvent.click(screen.getByRole('button',{name:/Log in/}));
    await waitFor(()=>expect(post).toHaveBeenCalledWith('/auth/token/',{email:'owner@example.com',password:'UniquePassword#92'}));
  });
});

describe('protected routes',()=>{
  it('redirects a signed-out user to login',()=>{
    render(<MemoryRouter initialEntries={['/private']}><AuthContext.Provider value={{user:null,setUser:vi.fn(),logout:vi.fn()}}><Routes><Route path="/private" element={<Guard><span>Private page</span></Guard>}/><Route path="/login" element={<span>Login page</span>}/></Routes></AuthContext.Provider></MemoryRouter>);
    expect(screen.getByText('Login page')).toBeInTheDocument();
    expect(screen.queryByText('Private page')).not.toBeInTheDocument();
  });
});
