import {afterEach,describe,expect,it,vi} from 'vitest';
import type {ReactElement} from 'react';
import {cleanup,fireEvent,render,screen} from '@testing-library/react';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {MemoryRouter,Route,Routes} from 'react-router-dom';
import App from '../App';
import {api,Musician,User} from '../api';
import {AuthContext} from '../App';
import {Dashboard,ProfileEdit} from '../pages/Private';
import {Profile} from '../pages/Public';

const musicianUser:User={id:9,username:'amara',email:'amara@example.com',display_name:'Amara Keys',role:'musician'};
const clientUser:User={id:2,username:'host',email:'host@example.com',display_name:'Event Host',role:'client'};
const fullProfile:Musician={id:9,display_name:'Amara Keys',instruments:[{id:1,name:'Piano',slug:'piano'},{id:2,name:'Keyboards',slug:'keyboards'}],primary_instrument:{id:1,name:'Piano',slug:'piano'},years_experience:8,bio:'Experienced pianist for live events, church services, and studio sessions.',city:'Accra',country:'Ghana',avatar_url:'https://storage.test/avatar.webp',created_at:'2026-06-15T12:00:00Z',profile_complete:true,demo_video_url:'https://storage.test/signed-demo',distance_km:null};
const incompleteProfile:Musician={...fullProfile,display_name:'',primary_instrument:null as unknown as Musician['primary_instrument'],instruments:[],bio:'',city:'',country:'',avatar_url:'',created_at:'',profile_complete:false,demo_video_url:null};
const booking={id:31,musician_name:'Amara Keys',client_name:'Event Host',event_name:'Wedding',event_type:'wedding',event_date:'2027-01-20',start_time:'18:00',end_time:'21:00',location:'Accra',notes:'',offered_fee:'150000.00',currency:'NGN',status:'pending',created_at:'2026-12-01T00:00:00Z'};

afterEach(()=>{cleanup();localStorage.clear();vi.restoreAllMocks()});

function renderAt(path:string,user:User|null){
  localStorage.setItem('instro_access','test-token');
  const get=vi.spyOn(api,'get').mockImplementation((url:string)=>{
    if(url==='/auth/me/')return Promise.resolve({data:user} as never);
    if(url==='/dashboard/')return Promise.resolve({data:{counts:{pending:1},total:1,recent:[booking]}} as never);
    if(url==='/musicians/me/profile/')return Promise.resolve({data:fullProfile} as never);
    if(url==='/instruments/')return Promise.resolve({data:{results:fullProfile.instruments}} as never);
    if(url===`/musicians/${fullProfile.id}/`)return Promise.resolve({data:fullProfile} as never);
    return Promise.resolve({data:{results:[],count:0,next:null}} as never);
  });
  const queryClient=new QueryClient({defaultOptions:{queries:{retry:false}}});
  return {get,...render(<QueryClientProvider client={queryClient}><MemoryRouter initialEntries={[path]}><App/></MemoryRouter></QueryClientProvider>)};
}

function renderComponent(element:ReactElement,user:User,route='/'){
  const queryClient=new QueryClient({defaultOptions:{queries:{retry:false}}});
  return render(<QueryClientProvider client={queryClient}><MemoryRouter initialEntries={[route]}><AuthContext.Provider value={{user,setUser:vi.fn(),logout:vi.fn()}}>{element}</AuthContext.Provider></MemoryRouter></QueryClientProvider>);
}

describe('public profile preview',()=>{
  it('opens the public profile preview from the musician dashboard using the own-profile endpoint',async()=>{
    const {get}=renderAt('/dashboard',musicianUser);
    expect(await screen.findByRole('heading',{name:/welcome back, amara/i})).toBeInTheDocument();
    const viewButtons=await screen.findAllByRole('link',{name:/View Public Profile/i});
    expect(viewButtons.length).toBeGreaterThan(0);
    expect(viewButtons[0].querySelector('svg')).toBeInTheDocument();
    fireEvent.click(viewButtons[0]);
    expect(await screen.findByText('Public Profile Preview')).toBeInTheDocument();
    expect(screen.getByRole('heading',{name:'Amara Keys',level:1})).toBeInTheDocument();
    expect(screen.getByText('Experienced pianist for live events, church services, and studio sessions.')).toBeInTheDocument();
    expect(screen.getAllByText('Accra, Ghana').length).toBeGreaterThan(0);
    expect(screen.getByText('8 years experience')).toBeInTheDocument();
    expect(screen.getAllByText('Piano').length).toBeGreaterThan(0);
    expect(screen.getByText('PRIMARY')).toBeInTheDocument();
    expect(screen.getByText('Keyboards')).toBeInTheDocument();
    expect(screen.getByText('June 2026')).toBeInTheDocument();
    expect(screen.queryByRole('button',{name:/Request a booking/i})).not.toBeInTheDocument();
    expect(screen.queryByRole('textbox',{name:/Search musicians/i})).not.toBeInTheDocument();
    expect(screen.queryByRole('link',{name:/Find musicians/i})).not.toBeInTheDocument();
    expect(screen.getByRole('link',{name:/Back to dashboard/i})).toHaveAttribute('href','/dashboard');
    expect(screen.getByText('Get Verified on Instro')).toBeInTheDocument();
    expect(get.mock.calls.map(args=>args[0])).toContain('/musicians/me/profile/');
    expect(get.mock.calls.filter(([url])=>String(url).startsWith('/musicians/')&&!String(url).includes('/me/'))).toHaveLength(0);
  });

  it('shows the signed demo video in the preview',async()=>{
    vi.spyOn(api,'get').mockResolvedValue({data:fullProfile} as never);
    renderComponent(<Routes><Route path="/profile/preview" element={<Profile preview/>}/></Routes>,musicianUser,'/profile/preview');
    expect(await screen.findByText('Public Profile Preview')).toBeInTheDocument();
    expect(screen.getByRole('heading',{name:'Amara Keys',level:1})).toBeInTheDocument();
    expect(document.querySelector('video')).toHaveAttribute('src','https://storage.test/signed-demo');
    expect(screen.queryByRole('button',{name:/Request a booking/i})).not.toBeInTheDocument();
  });

  it('guards the preview route so clients and guests cannot view it',async()=>{
    renderAt('/profile/preview',clientUser);
    expect(await screen.findByRole('heading',{name:/welcome back, event/i})).toBeInTheDocument();
    expect(screen.queryByText('Public Profile Preview')).not.toBeInTheDocument();
    cleanup();
    localStorage.clear();
    vi.spyOn(api,'get').mockResolvedValue({data:{results:[]}} as never);
    const queryClient=new QueryClient({defaultOptions:{queries:{retry:false}}});
    render(<QueryClientProvider client={queryClient}><MemoryRouter initialEntries={['/profile/preview']}><App/></MemoryRouter></QueryClientProvider>);
    expect(await screen.findByRole('heading',{name:/good to have you back/i})).toBeInTheDocument();
    expect(screen.queryByText('Public Profile Preview')).not.toBeInTheDocument();
  });

  it('renders the preview shell and verification announcement when no profile exists yet',async()=>{
    vi.spyOn(api,'get').mockResolvedValue({data:null} as never);
    renderComponent(<Routes><Route path="/profile/preview" element={<Profile preview/>}/></Routes>,musicianUser,'/profile/preview');
    expect(await screen.findByText('Public Profile Preview')).toBeInTheDocument();
    expect(screen.getByText(/Your musician profile isn't set up yet/)).toBeInTheDocument();
    expect(screen.getByRole('link',{name:/Back to dashboard/i})).toHaveAttribute('href','/dashboard');
    expect(screen.getByRole('link',{name:/Build your profile/i})).toHaveAttribute('href','/profile/edit');
    expect(screen.getByText('Get Verified on Instro')).toBeInTheDocument();
  });

  it('renders safely for an incomplete profile',async()=>{
    vi.spyOn(api,'get').mockResolvedValue({data:incompleteProfile} as never);
    renderComponent(<Routes><Route path="/profile/preview" element={<Profile preview/>}/></Routes>,musicianUser,'/profile/preview');
    expect(await screen.findByText('Public Profile Preview')).toBeInTheDocument();
    expect(screen.getByText(/Your profile is still in progress/)).toBeInTheDocument();
    expect(screen.getByRole('heading',{name:'Amara Keys',level:1})).toBeInTheDocument();
    expect(screen.getByText('Instrument not set')).toBeInTheDocument();
    expect(screen.getAllByText('Location not set').length).toBeGreaterThan(0);
    expect(screen.getByText('No biography added yet.')).toBeInTheDocument();
    expect(screen.getByText('No instruments selected yet.')).toBeInTheDocument();
    expect(screen.queryByRole('button',{name:/Request a booking/i})).not.toBeInTheDocument();
  });
});

describe('Instro Verification coming soon',()=>{
  it('shows the verification announcement on the musician dashboard and profile edit without a verified status',async()=>{
    vi.spyOn(api,'get').mockImplementation((url:string)=>{
      if(url==='/dashboard/')return Promise.resolve({data:{counts:{},total:0,recent:[]}} as never);
      if(url==='/musicians/me/profile/')return Promise.resolve({data:fullProfile} as never);
      if(url==='/instruments/')return Promise.resolve({data:{results:fullProfile.instruments}} as never);
      return Promise.resolve({data:{results:[]}} as never);
    });
    renderComponent(<Dashboard/>,musicianUser,'/dashboard');
    expect(await screen.findByText('Get Verified on Instro')).toBeInTheDocument();
    expect(screen.getByText('Coming Soon')).toBeInTheDocument();
    expect(screen.getByText(/Verification will help clients identify musicians who have completed Instro's verification process/)).toBeInTheDocument();
    expect(screen.getByText(/Verification plans and pricing will be announced soon/)).toBeInTheDocument();
    expect(screen.getByRole('heading',{name:/welcome back, amara/i}).textContent).not.toMatch(/verified/i);
    expect(screen.getAllByRole('link',{name:/View Public Profile/i}).every(link=>link.getAttribute('href')==='/profile/preview')).toBe(true);
    expect(screen.queryByRole('button',{name:/verify now|upgrade|subscribe|pay/i})).not.toBeInTheDocument();
    cleanup();
    renderComponent(<ProfileEdit/>,musicianUser,'/profile/edit');
    expect(await screen.findByText('Get Verified on Instro')).toBeInTheDocument();
    expect(screen.getByText('Coming Soon')).toBeInTheDocument();
    expect(screen.getAllByRole('link',{name:/View Public Profile/i}).every(link=>link.getAttribute('href')==='/profile/preview')).toBe(true);
  });

  it('shows the same coming-soon announcement on the public musician profile for clients',async()=>{
    vi.spyOn(api,'get').mockResolvedValue({data:fullProfile} as never);
    renderComponent(<Routes><Route path="/musicians/:id" element={<Profile/>}/></Routes>,clientUser,'/musicians/9');
    expect(await screen.findByRole('heading',{name:'Amara Keys',level:1})).toBeInTheDocument();
    expect(screen.getByText('Get Verified on Instro')).toBeInTheDocument();
    expect(screen.getByText('Coming Soon')).toBeInTheDocument();
    expect(screen.getByText(/Verification plans and pricing will be announced soon/)).toBeInTheDocument();
    expect(screen.getByRole('button',{name:/Request a booking/i})).toBeInTheDocument();
    expect(screen.getByRole('heading',{name:'Amara Keys',level:1}).textContent).not.toMatch(/verified/i);
  });

  it('does not show the musician verification announcement on the client dashboard',async()=>{
    vi.spyOn(api,'get').mockImplementation((url:string)=>url==='/dashboard/'?Promise.resolve({data:{counts:{},total:0,recent:[]}} as never):Promise.resolve({data:null} as never));
    renderComponent(<Dashboard/>,clientUser,'/dashboard');
    expect(await screen.findByRole('heading',{name:/welcome back, event/i})).toBeInTheDocument();
    expect(screen.queryByText('Get Verified on Instro')).not.toBeInTheDocument();
    expect(screen.queryByRole('link',{name:/View Public Profile/i})).not.toBeInTheDocument();
  });
});
