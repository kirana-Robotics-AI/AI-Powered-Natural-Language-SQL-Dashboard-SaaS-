import test from "node:test"
import assert from "node:assert/strict"
import {collect,validate} from "./imports.ts"

test("nested folders, duplicate basenames and invalid sizes",()=>{
 const files=["north/orders.csv","south/orders.CSV","notes.txt","blank.csv","huge.csv","limit.csv"].map((path,i)=>({
   webkitRelativePath:path,name:path.split("/").pop(),size:[10,20,1,0,500000001,500000000][i]
 }))
 const batch=collect(files,[],["orders"])
 assert.deepEqual(batch.map(x=>x.name),["orders_2","orders_3","blank","huge","limit"])
 assert.deepEqual(batch.filter(x=>!validate(x,batch,{orders:[]})).map(x=>x.name),["orders_2","orders_3","limit"])
 assert.match(validate(batch[2],batch,{}),/Empty/)
 assert.match(validate(batch[3],batch,{}),/500 MB/)
})
