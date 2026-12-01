// Read-only DOM geometry. Does not rewrite text, hide barriers or create pages.
({root, keywords}) => {
  const el = root || document.body;
  const visible = node => {
    const r=node.getBoundingClientRect(), s=getComputedStyle(node);
    return r.width>0 && r.height>0 && s.visibility!=='hidden' && s.display!=='none';
  };
  const regions=[];
  for (const keyword of keywords) {
    if (!keyword) continue;
    const nodes=[], walker=document.createTreeWalker(el,NodeFilter.SHOW_TEXT);
    let text='',node;
    while ((node=walker.nextNode())) {
      const parent=node.parentElement;
      if (!parent || parent.closest('script,style,noscript') || !visible(parent)) continue;
      nodes.push({node,start:text.length,end:text.length+node.textContent.length});text+=node.textContent;
    }
    const hay=text.toLowerCase(), needle=keyword.toLowerCase();let offset=0, at;
    while ((at=hay.indexOf(needle,offset))>=0) {
      // ASCII keywords are whole tokens: AI must not highlight the "ai" in said.
      const ascii=c=>!!c&&/[A-Za-z0-9_]/.test(c);
      if ((ascii(keyword[0])&&ascii(text[at-1])) || (ascii(keyword[keyword.length-1])&&ascii(text[at+keyword.length]))) {
        offset=at+Math.max(keyword.length,1);continue;
      }
      const a=nodes.find(n=>n.start<=at&&n.end>at), b=nodes.find(n=>n.start<at+keyword.length&&n.end>=at+keyword.length);
      if (a&&b) {
        const range=document.createRange();range.setStart(a.node,at-a.start);range.setEnd(b.node,at+keyword.length-b.start);
        for (const r of range.getClientRects()) if(r.width>0&&r.height>0)
          regions.push({keyword,x:r.x+scrollX,y:r.y+scrollY,width:r.width,height:r.height,coordinate_space:'document_css_px',method:'DOM_Range'});
      }
      offset=at+Math.max(keyword.length,1);
    }
  }
  return regions;
}
