import time,unittest
from email.utils import formatdate
from unittest.mock import patch
from akira.current_news import parse_feed,public_news,PublicRedirect,_CACHE


class CurrentNews(unittest.TestCase):
    def test_feed_dates_and_links_are_validated(self):
        def item(title,url,date):return f'<item><title>{title}</title><link>{url}</link><pubDate>{date}</pubDate></item>'
        raw='<rss><channel>'+item('New BTC','https://example.org/new',formatdate(time.time()-30,usegmt=True))+item('Old BTC','https://example.org/old',formatdate(time.time()-90000,usegmt=True))+item('Bad','javascript:alert(1)',formatdate(time.time(),usegmt=True))+item('No date','https://example.org/unknown','')+'</channel></rss>'
        rows=parse_feed(raw,'Publisher');self.assertEqual(len(rows),1);self.assertEqual(rows[0]['title'],'New BTC');self.assertEqual(rows[0]['kind'],'publisher_headline')

    def test_provider_failure_has_independent_fallback(self):
        _CACHE.clear();row={'title':'Bitcoin update','url':'https://example.org/news','published':time.time()-30,'kind':'publisher_headline'};diagnostic={}
        with patch('akira.research_hub.gdelt',side_effect=TimeoutError()),patch('akira.current_news.feed',return_value=[row]):
            self.assertEqual(len(public_news('bitcoin',diagnostic)),1)
            self.assertIn('GDELT',diagnostic['errors']);self.assertEqual(diagnostic['counts']['CoinDesk'],1)
        _CACHE.clear()

    def test_redirect_never_reaches_arbitrary_host(self):
        for url in ('http://www.coindesk.com/rss','https://example.org/','https://cointelegraph.com.evil.test/rss','https://user:pass@www.coindesk.com/rss','https://www.coindesk.com:444/rss'):
            with self.assertRaises(ValueError):PublicRedirect().redirect_request(None,None,302,'',{},url)


if __name__=='__main__':unittest.main()
