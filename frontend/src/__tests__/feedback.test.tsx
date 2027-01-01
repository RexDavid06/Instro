import {afterEach,expect,it,vi} from 'vitest';
import {cleanup,fireEvent,render,screen} from '@testing-library/react';
import {FeedbackDialog} from '../components/FeedbackDialog';
import axios from 'axios';
import {api} from '../api';

afterEach(()=>{cleanup();vi.restoreAllMocks()});
const onClose=vi.fn();
const renderDialog=()=>render(<FeedbackDialog open onClose={onClose}/>);

it('renders category, subject, description and send action',()=>{
  renderDialog();
  expect(screen.getByRole('dialog',{name:'Help us improve Instro'})).toBeInTheDocument();
  expect(screen.getByLabelText('Category')).toBeInTheDocument();
  expect(screen.getByLabelText('Subject')).toBeRequired();
  expect(screen.getByLabelText('Description')).toBeRequired();
  expect(screen.getByRole('button',{name:/Send feedback/})).toBeInTheDocument();
});

it('allows selecting a feedback category',()=>{
  renderDialog(); fireEvent.change(screen.getByLabelText('Category'),{target:{value:'bug_report'}});
  expect(screen.getByLabelText('Category')).toHaveValue('bug_report');
});

it('validates required fields before sending',()=>{
  const post=vi.spyOn(api,'post');
  renderDialog(); fireEvent.click(screen.getByRole('button',{name:/Send feedback/}));
  expect(screen.getByRole('alert')).toHaveTextContent('Add a subject and description');
  expect(post).not.toHaveBeenCalled();
});

it('shows a loading state and submits the feedback',async()=>{
  let resolve!:(value:unknown)=>void;
  const request=new Promise<unknown>(done=>{resolve=done});
  const post=vi.spyOn(api,'post').mockReturnValue(request as never);
  renderDialog();
  fireEvent.change(screen.getByLabelText('Subject'),{target:{value:'Results are missing'}});
  fireEvent.change(screen.getByLabelText('Description'),{target:{value:'The search page shows no musicians.'}});
  fireEvent.click(screen.getByRole('button',{name:/Send feedback/}));
  expect(screen.getByRole('button',{name:'Sending…'})).toBeDisabled();
  expect(post).toHaveBeenCalledWith('/feedback/',expect.objectContaining({category:'general_feedback',subject:'Results are missing',description:'The search page shows no musicians.'}));
  resolve({data:{}});
  expect(await screen.findByText('Thank you for helping us improve Instro! Your feedback has been received.')).toBeInTheDocument();
});

it('shows a useful error and keeps the entered feedback',async()=>{
  vi.spyOn(api,'post').mockRejectedValue(Object.assign(new axios.AxiosError('Request failed'),{response:{data:{detail:'Please try again later.'}}}));
  renderDialog();
  fireEvent.change(screen.getByLabelText('Subject'),{target:{value:'My report'}});
  fireEvent.change(screen.getByLabelText('Description'),{target:{value:'Some details'}});
  fireEvent.click(screen.getByRole('button',{name:/Send feedback/}));
  expect(await screen.findByRole('alert')).toHaveTextContent('Please try again later.');
  expect(screen.getByLabelText('Subject')).toHaveValue('My report');
});
