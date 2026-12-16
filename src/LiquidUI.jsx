// Presentation only. No accounts, fixtures, persistence or game actions live here.
import React from 'react';
import {Link} from 'react-router-dom';
import './lobbyPages.css';

const paths={
 plus:'M12 4v16M4 12h16',next:'M5 12h14m-6-6 6 6-6 6',prev:'M19 12H5m6 6-6-6 6-6',
 diagonal:'M5 19 19 5M6 5h13v13',clock:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 7v5l4 2',
 people:'M15 21v-2a6 5 0 0 0-12 0v2M13 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0M16 4q6 3 0 7M17 15q5 1 4 6',
 calendar:'M5 5h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V7q0-2 2-2ZM8 3v4M16 3v4M3 10h18M8 14h2M14 14h2M8 17h2',
 bell:'M5 10a7 7 0 1 1 14 0c0 6 2 6 2 8H3c0-2 2-2 2-8M10 21q2 2 4 0',
 search:'M18 10.5A7.5 7.5 0 1 1 3 10.5a7.5 7.5 0 1 1 15 0ZM16 16l5 5',
 grid:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
 list:'M3 5h2m4 0h12M3 12h2m4 0h12M3 19h2m4 0h12',
 check:'M4 12l5 5L20 6',shield:'M12 3 4 6v6q0 6 8 10 8-4 8-10V6zM8 12l3 3 5-6',
 settings:'M4 7h16M4 17h16M9 4v6M15 14v6',chart:'M4 20h17M7 16v-5M12 16V5M17 16V8',mail:'M3 5h18v14H3zM3 6l9 7 9-7'
};
export function Icon({name,size=18}){return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={paths[name]||paths.diagonal}/></svg>;}
export function SportPhoto({name}){
 const photos=typeof window!=='undefined'?window.unisport?.photos:[];
 const photo=photos?.find(photo=>photo.name.toLowerCase()===name?.toLowerCase());
 return photo?<img className="sportPhoto" src={photo.url} alt=""/>:<div className="sportFallback" aria-hidden="true">{name?.slice(0,1)||'U'}</div>;
}
export function CampusHeader({user,Brand,active}){
 const links=[['dashboard','Dashboard'],['lobbies','Lobbies'],['games','My hosting']];
 if(active==='cases')links.push(['cases','My cases']);
 if(user?.role==='SPORTS_COORDINATOR')links.push(['coordinator','Coordinator']);
 if(user?.role==='ADMINISTRATOR')links.push(['admin','Administrator']);
 return <header className="campusBar"><Brand/><nav className="tabs" aria-label="Campus navigation">{links.map(([path,label])=><Link key={path} to={'/'+path} aria-current={active===path?'page':undefined}>{label}</Link>)}</nav><div className="accountTools"><Link className="orb" to="/notifications" aria-label="Notifications"><Icon name="bell" size={20}/></Link><Link className="initials" to="/profile" aria-label="Your profile">{user?.name?.split(/\s+/).slice(0,2).map(word=>word[0]).join('').toUpperCase()}</Link></div></header>;
}
export function SportVisual({sport='Football',format,tag='Campus sports',className='',children}){
 return <div className={'lobbyPhoto '+className}><SportPhoto name={sport}/><div className="film"/><span className="frost"><i className="orange"/>{tag}</span><div><div className="sportTitle">{sport}</div>{format&&<div className="photoMeta">{format}</div>}{children}</div></div>;
}
export function CapacityMeter({confirmed=0,target=0,minimum}){
 const segments=Math.min(Math.max(0,target),40);
 return <div className="capacity"><div className="line"><strong>{confirmed} / {target} players</strong>{minimum!=null&&<span>Minimum {minimum}</span>}</div><div className="segments" role="meter" aria-label="Confirmed players" aria-valuemin={0} aria-valuemax={Math.max(1,target)} aria-valuenow={confirmed}>{Array.from({length:segments},(_,index)=><i key={index} className={index<confirmed/Math.max(1,target)*segments?'filled':''}/>)}</div></div>;
}
export function WorkspaceHero({tag,title,description,sport='Basketball',children}){
 return <section className="opHero"><SportPhoto name={sport}/><div className="film"/><span className="frost"><i className="orange"/>{tag}</span><div><h2>{title}</h2>{description&&<p>{description}</p>}{children}</div></section>;
}
