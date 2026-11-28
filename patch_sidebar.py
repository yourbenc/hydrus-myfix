import re

with open('C:/Projects/hydrus/hydrus-myfix/hydrus/client/gui/pages/ClientGUISidebarCore.py', 'r') as f:
    content = f.read()

new_method = '''
    def SetTagsByMediaResultsFromMediaResultsPanel( self, media_results: collections.abc.Collection[ ClientMediaResult.MediaResult ], tags_changed, capped_due_to_setting ):
        """
        Override to fetch global tag counts from the database instead of local counts from selected media.
        This shows the total number of files with each tag across all imported files.
        """
        self.cappedDueToSetting.emit( capped_due_to_setting )
        
        if not isinstance( media_results, set ):
            media_results = set( media_results )
        
        # Get tags from the selected media to know which tags to display
        # We still need to know what tags are present in the selection
        local_tags = set()
        for media_result in media_results:
            tags_manager = media_result.GetTagsManager()
            statuses_to_tags = tags_manager.GetStatusesToTags( self._service_key, self._tag_display_type )
            for status_tags in statuses_to_tags.values():
                local_tags.update( status_tags )
        
        if not local_tags:
            # No tags in selection, clear everything
            self._current_tags_to_count.clear()
            self._deleted_tags_to_count.clear()
            self._pending_tags_to_count.clear()
            self._petitioned_tags_to_count.clear()
            self._UpdateTerms()
            self._last_media_results = media_results
            self._DataHasChanged()
            return
        
        # Convert tag strings to tag IDs for database query
        try:
            tag_ids_to_tags = CG.client_controller.db.modules_tags_local_cache.GetTagIdsToTags( tags = local_tags )
            tag_ids = list( tag_ids_to_tags.keys() )
            tags_by_id = { tag_id: tag for tag_id, tag in tag_ids_to_tags.items() }
            
            # Query global counts from database
            # Use combined file service ID and combined tag service ID for "all imported files"
            file_service_id = CG.client_controller.db.modules_services.combined_file_service_id
            tag_service_id = CG.client_controller.db.modules_services.combined_tag_service_id
            
            # Get counts for current and pending tags
            global_counts = CG.client_controller.db.modules_mappings_counts.GetCountsEstimate(
                self._tag_display_type,
                tag_service_id,
                file_service_id,
                tag_ids,
                include_current_tags = True,
                include_pending_tags = True
            )
            
            # Update internal counters with global counts
            self._current_tags_to_count.clear()
            self._deleted_tags_to_count.clear()
            self._pending_tags_to_count.clear()
            self._petitioned_tags_to_count.clear()
            
            for tag_id, count in global_counts.items():
                if tag_id in tags_by_id:
                    tag = tags_by_id[ tag_id ]
                    if count > 0:
                        self._current_tags_to_count[ tag ] = count
            
        except Exception as e:
            # Fallback to original behavior if database query fails
            import traceback
            traceback.print_exc()
            super().SetTagsByMediaResultsFromMediaResultsPanel( media_results, tags_changed, capped_due_to_setting )
            return
        
        self._UpdateTerms()
        self._last_media_results = media_results
        self._DataHasChanged()


class Sidebar( QW.QScrollArea ):
'''

# Find the pattern and replace
old_pattern = r'(\n\n)class Sidebar\( QW\.QScrollArea \):'
match = re.search(old_pattern, content)
if match:
    new_content = content[:match.start()] + new_method + content[match.end():]
    with open('C:/Projects/hydrus/hydrus-myfix/hydrus/client/gui/pages/ClientGUISidebarCore.py', 'w') as f:
        f.write(new_content)
    print('Successfully patched ClientGUISidebarCore.py')
else:
    print('Could not find insertion point')
    idx = content.find('class Sidebar')
    if idx != -1:
        print(f'Found at index {idx}: {content[idx:idx+50]}')