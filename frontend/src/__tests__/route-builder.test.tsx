import { render, screen, cleanup } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { RouteGraphic } from '../components/RouteGraphic'
import { parseRoute } from '../lib/hooks'
import type { Graphic } from '../lib/routeProject'
afterEach(()=>{cleanup();vi.unstubAllGlobals()})
const graphic:Graphic={name:'test',samples:[{time:1,view:'a',frame:10,role:'receiver',x:20,y:10,method:'manual field estimate'}],separation:[],conflicts:[],warnings:[],experimental:true}
it('routes to the real multi-angle workspace',()=>{expect(parseRoute('#/workspace/builder')).toEqual({page:'workspace',sub:'builder'})})
it('does not invent separation from a single observation',()=>{
 vi.stubGlobal('fetch',vi.fn().mockResolvedValue({json:async()=>[]}))
 render(<RouteGraphic data={graphic} showVideo={false}/> )
 expect(screen.getByText('No simultaneous observed pair at this time.')).toBeInTheDocument()
 expect(screen.getByText(/Hollow points are manual field estimates/)).toBeInTheDocument()
})
it('withholds conflicting cross-view separation',()=>{
 vi.stubGlobal('fetch',vi.fn().mockResolvedValue({json:async()=>[]}))
 render(<RouteGraphic data={{...graphic,conflicts:[{time:1,role:'receiver',views:['a','b']}],separation:[{time:1,view:'a',frame:10,yards:2,method:'calibrated estimate'}]}} showVideo={false}/> )
 expect(screen.getByText('Views disagree; separation withheld.')).toBeInTheDocument()
})
