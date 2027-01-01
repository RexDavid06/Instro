import {afterEach,describe,expect,it,vi} from 'vitest';
import {cleanup,render,screen} from '@testing-library/react';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {MemoryRouter} from 'react-router-dom';
import App from '../App';
import {api} from '../api';

afterEach(()=>{cleanup();localStorage.clear();vi.restoreAllMocks()});

function renderAt(path:string){
  const client=new QueryClient({defaultOptions:{queries:{retry:false}}});
  return render(<QueryClientProvider client={client}><MemoryRouter initialEntries={[path]}><App/></MemoryRouter></QueryClientProvider>);
}

describe('application routes',()=>{
  it('renders the existing landing page at /',async()=>{
    vi.spyOn(api,'get').mockResolvedValue({data:{results:[]}} as never);
    renderAt('/');
    expect(await screen.findByRole('heading',{name:/find the right musician/i})).toBeInTheDocument();
  });

  it('renders Discover at /discover after session restoration completes',async()=>{
    localStorage.setItem('instro_access','test-token');
    let resolveMe:(value:{data:unknown})=>void=()=>{};
    vi.spyOn(api,'get').mockImplementation((url)=>url==='/auth/me/'?new Promise(resolve=>{resolveMe=resolve}) as never:Promise.resolve({data:{results:[],count:0,next:null}}) as never);
    renderAt('/discover');
    expect(screen.getByText(/INSTRO/)).toBeInTheDocument();
    resolveMe({data:{id:1,username:'player',email:'player@example.com',display_name:'Player',role:'client'}});
    expect(await screen.findByRole('heading',{name:/meet your next musician/i})).toBeInTheDocument();
  });

  it('redirects a musician away from discovery and removes marketplace navigation',async()=>{
    localStorage.setItem('instro_access','musician-token');
    vi.spyOn(api,'get').mockImplementation((url)=>url==='/auth/me/'?Promise.resolve({data:{id:2,username:'player',email:'player@example.com',display_name:'Player',role:'musician'}}) as never:Promise.resolve({data:{results:[]}}) as never);
    renderAt('/discover');
    expect(await screen.findByRole('heading',{name:/welcome back/i})).toBeInTheDocument();
    expect(screen.queryByRole('link',{name:/find musicians/i})).not.toBeInTheDocument();
    expect(screen.queryByRole('textbox',{name:/search musicians/i})).not.toBeInTheDocument();
  });

  it('redirects unauthenticated discovery visits to login',async()=>{
    renderAt('/musicians/42');
    expect(await screen.findByRole('heading',{name:/good to have you back/i})).toBeInTheDocument();
  });

  it('shows a Not Found page for an invalid route without redirecting',async()=>{
    renderAt('/this-route-does-not-exist');
    expect(await screen.findByRole('heading',{name:'Page not found'})).toBeInTheDocument();
  });

  it('shows the official Instro support email on the contact page',async()=>{
    vi.spyOn(api,'get').mockResolvedValue({data:{results:[]}} as never);
    renderAt('/contact');
    const email=await screen.findByRole('link',{name:/instrosupport@gmail.com/});
    expect(email).toHaveAttribute('href','mailto:instrosupport@gmail.com');
    expect(screen.queryByText(/Update this address/)).not.toBeInTheDocument();
  });
});
