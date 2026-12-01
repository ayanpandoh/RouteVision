import { useEffect, useState } from 'react'
import { RouteGraphic } from '../components/RouteGraphic'
import { request, type Graphic } from '../lib/routeProject'
import { FieldPlay } from './FieldPlay'
import type { Demo } from './data'

export function PublishedRoute({d}:{d:Demo;mode?:string}){
 const [g,setG]=useState<Graphic|null>(null)
 useEffect(()=>{let live=true;request<Graphic>('/api/welcome-route').then(g=>{if(live)setG(g)}).catch(()=>{});return()=>{live=false}},[])
 return <div>{g?<RouteGraphic data={g}/>:<FieldPlay d={d}/>}<a className="mt-4 inline-block border-b border-line2 pb-1 text-sm" href="#/workspace/builder">Build or edit this graphic from multiple angles →</a></div>
}
