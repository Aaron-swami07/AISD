import React,{useLayoutEffect} from 'react';
import ConnectedAdmin from './AdminPanels.jsx';
import {isAdministrator} from './admin-api.mjs';
import {Link,Navigate} from 'react-router-dom';
import './campus.css';
import './operations.css';
import './admin.css';
import {CampusHeader} from './LiquidUI.jsx';

export default function AdminLive({user,Brand}){
 useLayoutEffect(()=>{window.unisport.setPage(false);document.title='Administrator · UniSport AI';window.scrollTo(0,0);},[]);
 if(!user)return <Navigate to="/login" replace/>;
 const allowed=isAdministrator(user);
 return <div className="campus liveCampus liveOperations admin liquidCampus"><CampusHeader {...{user,Brand}} active="admin"/><div role="main" className="campusContent ops"><div className="pageHead"><div><h1>Administrator<em>.</em></h1><p className="subhead">Your university sports community · Campus time (IST)</p></div></div>{allowed?<ConnectedAdmin key={user.id} user={user}/>:<section className="opBox opPad"><h2>Administrator access required</h2><p role="alert">This page requires the Administrator role.</p><Link className="outline" to="/dashboard">Back to dashboard</Link></section>}<div className="campusFoot"><Link to="/profile">Your university account ↗</Link></div></div></div>;
}
