import { expect, it } from 'vitest'
import { fieldFrame, type Spatial } from '../landing/FieldPlay'
it('never extends calibration beyond its supported range or fills missing observations',()=>{
 const frame={players:[],separation:null,H:[]}
 const s={valid_range:[0,1],frames:[frame,null,frame]} as unknown as Spatial
 expect(fieldFrame(s,0)).toBe(frame)
 expect(fieldFrame(s,1)).toBeNull()
 expect(fieldFrame(s,2)).toBeNull()
 expect(fieldFrame(s,-1)).toBeNull()
})
